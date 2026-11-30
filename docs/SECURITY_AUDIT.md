# Security audit

Scope: backend (`backend/`), front end (`frontend/`), dependencies, Docker files. Method: reading the code, running the test suite, `npm audit`. No external penetration test. Date: November 2026.

## Fixed in this branch

| # | Issue | Where | Fix | Test |
|---|---|---|---|---|
| 1 | Arbitrary file read: `/api/documents/{path}` accepted absolute paths and `..` | `app.py` | Path resolved with `realpath` and refused outside `data/documents` (symlinks included) | `test_documents.py` |
| 2 | HTML documents served inline from the API origin (stored XSS) | `app.py` | HTML is served as `text/plain` | `test_html_document_is_served_as_text` |
| 3 | Upload wrote the client-supplied filename to disk (path traversal, overwrite) | `app.py` | Name sanitised and prefixed with a random id; extension allow-list; size cap (`MAX_UPLOAD_MB`) | `test_rag.py` |
| 4 | CORS `*` with credentials | `app.py` | Origins from `CORS_ORIGINS`, default is the local dev servers; no credentials | `test_cors_allows_dev_origin_only` |
| 5 | `change-model` joined a user-supplied filename to the model directory | `app.py` | Basename and `.gguf` extension required | `test_change_model_rejects_path_traversal` |
| 6 | API keys printed in logs (`print(model_info)`, key prefixes) | `app.py` | Debug prints removed | review |
| 7 | SerpAPI key persisted in `turbosearch_quota.json`; marker file `serpapi_available.txt` written | `turbosearch.py`, `app.py` | Key excluded from the saved JSON; marker file no longer written | `test_serpapi_key_not_persisted_to_disk` |
| 8 | SerpAPI key echoed (first characters) in responses, and present in `requests` error messages sent to the client | `app.py`, `turbosearch.py` | Response says `configured`; errors only report the exception type | `test_api_key_not_leaked_in_errors` |
| 9 | Web search results pasted raw into the system prompt (prompt injection through snippets, `javascript:` links) | `turbosearch.py` | Results cleaned, truncated, only http(s) links kept, placed in a delimited block labelled as untrusted | `test_context_is_delimited_and_filtered` |
| 10 | Outgoing search request without timeout, unbounded `max_results` | `turbosearch.py` | 15 s timeout, `max_results` between 1 and 10 | `test_max_results_is_bounded` |
| 11 | RAG collection names unvalidated | `app.py` | Pattern `[A-Za-z0-9][A-Za-z0-9_-]{2,62}` | `test_invalid_collection_name_is_rejected` |
| 12 | Errors turned into HTTP 500 (a 404 or 403 raised inside `try/except Exception`) | `app.py` | `HTTPException` is re-raised | tests above |
| 13 | New URL ingestion could reach internal services (SSRF) | `research/web.py` | http(s) only, no credentials in URL, all resolved addresses must be public, redirects re-validated, size and time caps | `test_research.py` |
| 14 | Server bound to `0.0.0.0` by `start_app.sh` | `start_app.sh` | `127.0.0.1` (Docker publishes only on the loopback of the host) | review |
| 15 | Python and npm dependencies years old (FastAPI 0.103, LangChain 0.0.x, Vite 5, React Router 6, ...) with 11 known npm advisories | `requirements.txt`, `package.json` | Upgraded; 14 unused npm packages removed; `npm audit` reports 0 vulnerabilities | CI runs `npm audit --audit-level=high` |
| 16 | `package-lock.json` was git-ignored (non-reproducible installs) | `.gitignore` | Lock file committed, CI uses `npm ci` | CI |

## Not fixed (open)

1. **No authentication.** Anyone who can reach port 8000 can read, add and delete documents and spend your API credits. The default is loopback only. Do not expose it without a reverse proxy that adds authentication.
2. **Provider keys in the browser.** The legacy settings page keeps provider keys in `localStorage` (readable by any script on the page) and sends them to the backend, which holds them in memory. Prefer setting them in `backend/.env`.
3. **Gemini key in a query string.** The legacy Gemini adapter calls `...:generateContent?key=...`, which can end up in proxy logs. The URL is not logged by this code.
4. **DNS rebinding in URL ingestion.** The host is resolved and checked, then `requests` resolves it again when connecting. An attacker-controlled DNS server could answer differently the second time. Fixing it needs a custom connection that pins the checked address.
5. **Prompt injection from documents cannot be fully prevented.** The prompt marks passages as data and the verifier flags unsupported sentences, but a determined document can still steer a weak model. Treat answers over untrusted documents with the same care as the documents.
6. **PDF parsing runs in the server process.** pypdf is pure Python and is updated regularly, but a malicious PDF can still use a lot of CPU or memory. The upload size cap helps; there is no per-document time limit.
7. **No rate limiting.** Add it at the proxy if the API is shared.
8. **Legacy RAG pages and the Chroma index** use the old hashing embeddings and do not benefit from the changes to the new pipeline.
9. **Docker files were written but not built here** (the Docker daemon was not available on the machine used for this work). They follow standard patterns, but treat them as untested until `docker compose up --build` has run once.
