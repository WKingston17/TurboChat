# Backend

FastAPI application. Start from the repository root with `make backend`, or here with `uvicorn app:app --port 8000`.

- `research/`: the document research engine (ingestion, retrieval, generation, verification). API under `/research`, interactive docs at `/docs`.
- `app.py`: legacy chat endpoints (provider adapters, streaming, Chroma RAG, web search).
- `eval/`: corpus, questions and the evaluation harness (`python -m eval.run_eval`).
- `tests/`: `python -m pytest`.

Configuration: `.env.example`. Architecture: `../docs/ARCHITECTURE.md`.
