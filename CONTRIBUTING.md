# Contributing

This is a personal project. Issues and pull requests are welcome, I answer when I can.

## Set up

```bash
make setup      # Python venv in backend/.venv and npm ci in frontend/
make test       # backend tests
make eval       # evaluation harness
make backend    # API on http://127.0.0.1:8000
make frontend   # UI on http://localhost:3000
```

Without `make`: `pip install -r backend/requirements-dev.txt`, then `cd backend && python -m pytest`, and `cd frontend && npm ci && npm run build`.

## Before opening a pull request

- `make test` and `npm run build` pass. CI runs both, plus `npm audit`.
- A change to retrieval, chunking or verification comes with a run of `make eval`. If the numbers move, say so in the pull request and update the table in the README. Do not write numbers in the docs that the harness did not produce.
- New questions for the evaluation go in `backend/eval/questions.json`, with the exact evidence string from a corpus file.
- No secrets, no personal documents, no model files in commits. `backend/.env` and `backend/data/` are ignored; keep it that way.
- Security problems: open an issue without exploit details, or contact me through my GitHub profile.

## Layout

See `docs/ARCHITECTURE.md`. The code that matters is in `backend/research/`. `legacy/` holds code that is no longer used.
