"""Récupération hybride : BM25 + vecteurs, fusion RRF, puis reranking."""
import math
from collections import Counter
from typing import List, Optional

import numpy as np

from .store import Store, StoredChunk
from .text import terms

RRF_K = 60


class BM25:
    def __init__(self, docs: List[List[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = [Counter(d) for d in docs]
        self.len = np.array([len(d) for d in docs], dtype=np.float32)
        self.avg = float(self.len.mean()) if len(docs) else 0.0
        df = Counter()
        for d in self.docs:
            df.update(d.keys())
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: List[str]) -> np.ndarray:
        out = np.zeros(len(self.docs), dtype=np.float32)
        for i, d in enumerate(self.docs):
            norm = self.k1 * (1 - self.b + self.b * self.len[i] / (self.avg or 1))
            s = 0.0
            for t in set(query):
                f = d.get(t)
                if f:
                    s += self.idf.get(t, 0.0) * f * (self.k1 + 1) / (f + norm)
            out[i] = s
        return out


class Hit:
    def __init__(self, chunk: StoredChunk, score: float, parts: dict):
        self.chunk, self.score, self.parts = chunk, score, parts


def _rank(scores: np.ndarray) -> dict:
    order = np.argsort(-scores, kind="stable")
    return {int(i): r for r, i in enumerate(order) if scores[i] > 0}


class Retriever:
    def __init__(self, store: Store, embedder):
        self.store, self.embedder = store, embedder
        self._version = -1
        self._chunks: List[StoredChunk] = []
        self._vecs = np.zeros((0, 1), dtype=np.float32)
        self._bm25: Optional[BM25] = None
        self._terms: List[set] = []

    def _refresh(self):
        if self._version == self.store.version:
            return
        self._chunks, self._vecs = self.store.load_all()
        toks = [terms(c.heading + " " + c.text) for c in self._chunks]
        self._bm25 = BM25(toks)
        self._terms = [set(t) for t in toks]
        self._version = self.store.version

    def search(self, query: str, k: int = 5, rerank: bool = True, hybrid: bool = True, pool: int = 20) -> List[Hit]:
        with self.store.lock:
            self._refresh()
            if not self._chunks:
                return []
            q_terms = terms(query)
            bm = self._bm25.scores(q_terms)
            if hybrid:
                qv = self.embedder.embed([query])[0]
                dense = np.einsum("ij,j->i", self._vecs, qv)
            else:
                dense = np.zeros(len(self._chunks), dtype=np.float32)
            r_bm, r_dense = _rank(bm), _rank(np.maximum(dense, 0))
            fused = {}
            for ranks in (r_bm, r_dense) if hybrid else (r_bm,):
                for i, r in ranks.items():
                    fused[i] = fused.get(i, 0.0) + 1.0 / (RRF_K + r + 1)
            if not fused:
                return []
            top = sorted(fused, key=fused.get, reverse=True)[: max(pool, k)]
            fmax = max(fused[i] for i in top)
            hits = []
            for i in top:
                parts = {"bm25": float(bm[i]), "dense": float(dense[i]), "rrf": fused[i] / fmax}
                score = parts["rrf"]
                if rerank:
                    score = self._rerank_score(query, q_terms, i, parts)
                hits.append(Hit(self._chunks[i], score, parts))
            hits.sort(key=lambda h: h.score, reverse=True)
            return hits[:k]

    def _rerank_score(self, query: str, q_terms: List[str], i: int, parts: dict) -> float:
        """
        Reranker heuristique (pas un cross-encoder) : mélange le score de fusion
        avec la couverture des termes de la question, les bigrammes exacts
        présents dans le passage et le recoupement avec le titre de section.
        """
        qset = set(q_terms)
        if not qset:
            return parts["rrf"]
        chunk = self._chunks[i]
        coverage = len(qset & self._terms[i]) / len(qset)
        text_terms = terms(chunk.text)
        bigrams = set(zip(text_terms, text_terms[1:]))
        q_bi = set(zip(q_terms, q_terms[1:]))
        phrase = len(q_bi & bigrams) / len(q_bi) if q_bi else 0.0
        head_terms = set(terms(chunk.heading))
        heading = len(qset & head_terms) / len(qset) if head_terms else 0.0
        return 0.40 * parts["rrf"] + 0.35 * coverage + 0.15 * phrase + 0.10 * heading
