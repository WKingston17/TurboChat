"""Façade : ingestion de documents et questions-réponses citées et vérifiées."""
import os
import re
from typing import Optional

from .documents import Block, chunk_blocks, parse_html, parse_markdown, parse_pdf, parse_text
from .embeddings import make_embedder
from .llm import make_provider
from .retrieval import Retriever
from .store import Store
from .verify import check_answer, summarize
from . import web

SUPPORTED = {".pdf", ".md", ".markdown", ".txt", ".html", ".htm"}


class IngestError(ValueError):
    pass


class Engine:
    def __init__(self, store: Store, embedder, provider):
        self.store, self.embedder, self.provider = store, embedder, provider
        self.retriever = Retriever(store, embedder)

    @classmethod
    def from_env(cls, data_dir: str, env=os.environ) -> "Engine":
        return cls(Store(os.path.join(data_dir, "research.db")), make_embedder(env), make_provider(env))

    # ---- ingestion
    def ingest_bytes(self, name: str, data: bytes, source: Optional[str] = None) -> dict:
        ext = os.path.splitext(name)[1].lower()
        if ext not in SUPPORTED:
            raise IngestError(f"Type non pris en charge : {ext or 'sans extension'}")
        existing = self.store.find_by_hash(data)
        if existing:
            return {"id": existing, "name": name, "chunks": 0, "duplicate": True}
        try:
            if ext == ".pdf":
                blocks = parse_pdf(data)
            elif ext in (".html", ".htm"):
                _, blocks = parse_html(data.decode("utf-8", errors="replace"))
            elif ext in (".md", ".markdown"):
                blocks = parse_markdown(data.decode("utf-8", errors="replace"))
            else:
                blocks = parse_text(data.decode("utf-8", errors="replace"))
        except Exception as e:  # PDF corrompu, etc.
            raise IngestError(f"Lecture impossible : {type(e).__name__}") from e
        chunks = chunk_blocks(blocks)
        if not chunks:
            raise IngestError("Aucun texte extractible (PDF scanné ?)")
        vectors = self.embedder.embed([c.heading + "\n" + c.text if c.heading else c.text for c in chunks])
        doc_id = self.store.add_document(name, source or name, data, chunks, vectors, self.embedder.name)
        return {"id": doc_id, "name": name, "chunks": len(chunks), "duplicate": False}

    def ingest_url(self, url: str) -> dict:
        final, ctype, data = web.fetch(url)
        if ctype == "application/pdf":
            name = (final.rstrip("/").rsplit("/", 1)[-1] or "document") + ("" if final.lower().endswith(".pdf") else ".pdf")
        elif ctype in ("text/html", "application/xhtml+xml"):
            title, _ = parse_html(data.decode("utf-8", errors="replace"))
            name = (re.sub(r"[^\w .-]", "", title)[:80].strip() or final.split("//", 1)[-1][:80]) + ".html"
        else:
            name = final.rstrip("/").rsplit("/", 1)[-1] or "page.txt"
            if os.path.splitext(name)[1].lower() not in SUPPORTED:
                name += ".txt"
        return self.ingest_bytes(name, data, source=final)

    # ---- questions
    def ask(self, question: str, k: int = 5, rerank: bool = True, hybrid: bool = True) -> dict:
        hits = self.retriever.search(question, k=k, rerank=rerank, hybrid=hybrid)
        passages = [
            {
                "n": i,
                "file": h.chunk.doc_name,
                "source": h.chunk.source,
                "page": h.chunk.page,
                "heading": h.chunk.heading,
                "text": h.chunk.text,
                "score": round(h.score, 3),
            }
            for i, h in enumerate(hits, start=1)
        ]
        if not passages:
            answer = "Je ne trouve pas de réponse à cette question dans les documents."
        else:
            answer = self.provider.generate(question, passages)
        checks = check_answer(answer, passages)
        used = sorted({n for c in checks for n in c["citations"]})
        citations = []
        for c in checks:
            if c["quote"] and c["status"].startswith("supported"):
                p = next(p for p in passages if p["n"] == c["quote"]["n"])
                citations.append(
                    {"n": p["n"], "file": p["file"], "page": p["page"], "heading": p["heading"], "quote": c["quote"]["text"]}
                )
        return {
            "question": question,
            "answer": answer,
            "provider": self.provider.name,
            "embedder": self.embedder.name,
            "sentences": checks,
            "verification": summarize(checks),
            "citations": citations,
            "passages": passages,
        }
