# TurboChat

[Français](README.fr.md)

A local-first research assistant for your own documents. You add PDFs, Markdown files, text files or web pages, ask a question, and get an answer where every sentence points to a passage (file, page, quoted text). A verification step compares each sentence of the answer with the passages that were retrieved and flags the ones they do not support.

![The research page: documents, a question, a verified answer with its sources](docs/img/research.png)

## Why

I wanted answers I can check. Most "chat with your PDF" tools give a fluent paragraph and leave you to trust it. Here the answer comes with the passages it relied on, and a sentence that the passages do not back is highlighted instead of being passed off as fact.

This repository began as a school-help chat app with quizzes. That scope moved to a separate project, and the quiz code is now parked in `legacy/quiz/`.

## What it does

- Ingests PDF (page numbers kept), Markdown and HTML (heading hierarchy kept), plain text, and URLs.
- Cuts documents into chunks that follow their structure: a chunk does not cross a heading.
- Retrieves with BM25 and vector similarity, fuses the rankings (reciprocal rank fusion) and reranks the top 20 with a heuristic score.
- Answers with a configurable generator: nothing at all (extractive, offline), a local model through Ollama, or any OpenAI-compatible API.
- Cites the file, page, section and the exact sentence from the source.
- Verifies each answer sentence: unknown citation, invented number, terms absent from the cited passages, or flipped negation.
- Says it does not know when nothing relevant is found.

It also still contains the older chat page, provider adapters and a Chroma-based RAG page, see "Limits".

## Stack

Python 3.10+, FastAPI, SQLite, NumPy, pypdf, BeautifulSoup. React 18, Vite 7, Mantine. Optional: Ollama or any OpenAI-compatible endpoint.

## Run it

```bash
make setup      # venv in backend/.venv, npm ci in frontend/
make backend    # http://127.0.0.1:8000
make frontend   # http://localhost:3000
```

Open http://localhost:3000, add a document, ask a question. With no configuration the answers are extractive: sentences copied from your documents. To get written answers, configure a generator in `backend/.env` (copy `backend/.env.example`):

```bash
# Local, with Ollama (ollama pull llama3.1:8b ; ollama pull nomic-embed-text)
LLM_PROVIDER=ollama
LLM_MODEL=llama3.1:8b
EMBEDDINGS=ollama

# or any OpenAI-compatible API
LLM_PROVIDER=openai
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=llama-3.3-70b-versatile
LLM_API_KEY=...
```

If you change `EMBEDDINGS`, re-add your documents: vectors from different embedders are not comparable.

With Docker: `docker compose up --build`, then http://localhost:3000. (I wrote these files but could not build them on the machine I used, see `docs/SECURITY_AUDIT.md`.)

If port 8000 is taken on your machine, run the backend with `--port` and set `VITE_API_URL` and `CORS_ORIGINS` to match.

## Tests and evaluation

```bash
make test    # 52 tests: API, ingestion, retrieval, verifier, security checks
make eval    # evaluation harness
```

CI (`.github/workflows/ci.yml`) runs the tests on Python 3.10 and 3.12, builds the front end and runs `npm audit`.

### Evaluation results

Run with `make eval` on the default configuration (extractive generator, hashing embeddings, no network). Raw numbers: `docs/eval-results.json`.

Corpus: 8 short documents (SQLite, Git, HTTP caching, TLS 1.3, Rust ownership, PostgreSQL MVCC, Docker layers, OAuth 2.0), written for this repository, in French and English. Questions: 24 answerable, each with a known evidence sentence, and 6 unanswerable.

| Retrieval | hit@1 | hit@3 | hit@5 | MRR |
|---|---|---|---|---|
| BM25 only | 1.00 | 1.00 | 1.00 | 1.00 |
| BM25 + vectors (RRF) | 0.96 | 0.96 | 1.00 | 0.97 |
| BM25 + vectors + rerank | 1.00 | 1.00 | 1.00 | 1.00 |

| Answers (extractive generator) | Result |
|---|---|
| Answers containing the expected information | 0.75 |
| Answer sentences judged supported by the verifier | 1.00 |
| Citations whose quote is verbatim from the cited passage | 1.00 |
| Abstention on the 6 unanswerable questions | 1.00 |

| Verifier, 24 hand-labelled sentences (10 supported, 14 unsupported) | Result |
|---|---|
| Precision on "unsupported" | 1.00 |
| Recall on "unsupported" | 0.93 (13 of 14) |

How to read this, honestly:

- The corpus is small and the questions share many words with their evidence, so every retrieval variant is at or near the ceiling. These numbers show the pipeline works on easy cases. They do not show that reranking or vectors help, and they say nothing about large or messy collections.
- With the hashing embedder the vector side is lexical, so "hybrid" is two lexical signals. I did not measure semantic embeddings (Ollama, OpenAI): the code path exists and is covered by a mocked test only.
- The extractive generator copies source sentences, so a faithfulness of 1.00 is expected and proves little. The meaningful faithfulness test is the verifier on labelled sentences, and I wrote those sentences and the verifier's rules myself, so the recall figure is optimistic. The one miss is an antonym ("prevents" vs "allows") that a lexical check cannot see.
- I did not run the harness against a real LLM. To do it, set `LLM_PROVIDER` and run `make eval`.

## Architecture

```mermaid
flowchart LR
    UI[React UI] --> API[FastAPI /research]
    API --> ING[Ingestion: PDF, MD, HTML, URL]
    API --> RET[Retriever: BM25 + vectors + rerank]
    API --> GEN[Generator: extractive / Ollama / OpenAI-compatible]
    API --> VER[Verifier]
    ING --> DB[(SQLite)]
    RET --> DB
```

Details, with the retrieval and verification rules: `docs/ARCHITECTURE.md`.

## Security

The audit and what is still open are in `docs/SECURITY_AUDIT.md`. In short: the API has no authentication and listens on loopback by default; URL ingestion refuses non-public addresses; uploads are filtered by extension and size; secrets are never written to disk or logged.

## Limits

- The verifier is lexical. It catches added claims, wrong numbers, bad citations and flipped negations, not subtle contradictions.
- A chunk records the page where it starts; a chunk that runs over a page break cites the first page.
- Scanned PDFs have no text and are rejected (no OCR).
- The index is rebuilt in memory when documents change: fine for thousands of chunks, not millions.
- The older chat, token-usage and Chroma RAG pages are still in the app. They share `app.py` and use the old pipeline. The new work is in `backend/research/` and the "Recherche documentaire" page. The UI text is in French.

## Notes

The first commits of this repository carry the placeholder address `nazir.yaye@example.com`. That is not a real mailbox; the account is [WKingston17](https://github.com/WKingston17). I left the history as it is.

## Licence

MIT, see `LICENSE`.
