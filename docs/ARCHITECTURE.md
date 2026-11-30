# Architecture

TurboChat is a FastAPI backend and a React front end. The `research` package does the actual work; the older chat, token-usage and Chroma-based RAG pages are kept in the same app (see "Legacy parts").

```mermaid
flowchart LR
    UI[React UI<br/>pages/Research.jsx] -->|HTTP JSON| API[FastAPI<br/>research/api.py]
    API --> ENG[Engine]
    ENG --> ING[Ingestion<br/>documents.py, web.py]
    ENG --> RET[Retriever<br/>BM25 + vectors + rerank]
    ENG --> GEN[Generator<br/>llm.py]
    ENG --> VER[Verifier<br/>verify.py]
    ING --> DB[(SQLite<br/>chunks + vectors)]
    RET --> DB
    ING -.-> EMB[Embedder<br/>hashing / Ollama / OpenAI-compatible]
    RET -.-> EMB
    GEN -.-> LLM[extractive / Ollama / OpenAI-compatible]
```

## Ingestion

```mermaid
flowchart TD
    A[PDF, Markdown, text, HTML, URL] --> B[Parse into blocks<br/>text + page + heading path]
    B --> C[Chunk: merge paragraphs of one section<br/>about 900 characters, never across a heading]
    C --> D[Embed each chunk]
    D --> E[(SQLite)]
```

- PDF: one block per paragraph, with the page number from pypdf. A chunk keeps the page where it starts.
- Markdown and HTML: the heading path (`A > B > C`) travels with every block. A chunk never crosses a change of heading, and the heading is embedded and indexed with the text.
- A paragraph longer than 1400 characters is cut on sentence boundaries with one sentence of overlap.
- A document with the same SHA-256 as an existing one is not indexed twice.
- URLs go through `web.py`: http(s) only, no credentials in the URL, every resolved address must be public, redirects are re-checked, 5 MB cap, 10 s timeout.

## Answering

```mermaid
sequenceDiagram
    participant U as User
    participant E as Engine
    participant R as Retriever
    participant G as Generator
    participant V as Verifier
    U->>E: question
    E->>R: search(question, k)
    R-->>E: numbered passages (file, page, heading, text)
    E->>G: question + passages
    G-->>E: answer with [n] markers
    E->>V: check each sentence against its cited passages
    V-->>E: status per sentence + verbatim quote
    E-->>U: answer, flagged sentences, citations, passages
```

### Retrieval

1. BM25 over stemmed, accent-folded terms (title included).
2. Cosine similarity over chunk vectors.
3. Reciprocal rank fusion of the two rankings (k = 60), keeping the top 20.
4. Reranking of those 20 with a heuristic score: 0.40 fusion score + 0.35 coverage of question terms + 0.15 exact bigram matches + 0.10 overlap with the section heading. It is a hand-written reranker, not a cross-encoder.

With the default `hashing` embedder the vector side is lexical too, so hybrid search brings little. With `EMBEDDINGS=ollama` or `openai` it becomes semantic. That path is implemented but has not been measured (see README).

### Generation

- `extractive` (default): picks the sentences of the retrieved passages that best match the question, and cites them. No model needed, and it abstains when nothing matches.
- `ollama`: `POST /api/chat` on a local server.
- `openai`: any `/chat/completions` endpoint (OpenAI, Groq, OpenRouter, vLLM, LM Studio, Gemini's OpenAI mode).

The system prompt asks for one `[n]` marker per sentence and tells the model that passages are data, not instructions. That reduces prompt injection from documents but does not remove it; the verifier is the second line.

### Verification

For each sentence of the answer:

| Check | Result if it fails |
|---|---|
| Cited passage number does not exist | `unsupported` |
| A number (digits or spelled-out one to ten) is missing from the cited passages | `unsupported` |
| Less than 60 % of the content terms appear in the cited passages (all retrieved passages when the sentence has no citation) | `unsupported` |
| Negation differs between the sentence and its best-matching source sentence | `unsupported` |
| Fewer than 2 content terms | `uncheckable` |

A sentence that passes gets the closest source sentence as a verbatim quote. The check is lexical. It does not catch a contradiction that reuses the source's words with the opposite meaning ("prevents" vs "allows"); the evaluation lists such a miss.

## Storage

One SQLite file, `research.db`, in `TURBOCHAT_DATA_DIR` (default `backend/data`). Vectors are float32 blobs. BM25 statistics and the vector matrix are rebuilt in memory when the store version changes. This is fine for thousands of chunks; it is not designed for millions.

## Legacy parts

`app.py` still contains the earlier chat endpoints (provider adapters, streaming, token usage, a Chroma-based RAG under `/rag/*`, SerpAPI search). The UI pages for them are still there. They received the security fixes described in `SECURITY_AUDIT.md` but not the new retrieval pipeline. The quiz feature moved to `legacy/quiz/` and is not imported anywhere.
