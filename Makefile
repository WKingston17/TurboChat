# Development shortcuts. `make help` lists the targets.
PYTHON ?= python3
VENV   ?= backend/.venv
BIN     = $(VENV)/bin

.PHONY: help setup backend frontend test eval build docker-up docker-down

help:
	@echo "make setup      install dependencies (Python venv + npm)"
	@echo "make backend    run the API on http://127.0.0.1:8000"
	@echo "make frontend   run the UI on http://localhost:3000"
	@echo "make test       run the backend tests"
	@echo "make eval       run the evaluation harness"
	@echo "make build      build the frontend"
	@echo "make docker-up  run everything with docker compose"

setup: $(BIN)/activate frontend/node_modules

$(BIN)/activate: backend/requirements.txt backend/requirements-dev.txt
	$(PYTHON) -m venv $(VENV)
	$(BIN)/pip install -U pip
	$(BIN)/pip install -r backend/requirements-dev.txt
	@touch $@

frontend/node_modules: frontend/package.json frontend/package-lock.json
	cd frontend && npm ci
	@touch $@

backend: $(BIN)/activate
	@test -f backend/.env || cp backend/.env.example backend/.env
	cd backend && .venv/bin/uvicorn app:app --host 127.0.0.1 --port 8000 --reload

frontend: frontend/node_modules
	cd frontend && npm run dev

test: $(BIN)/activate
	cd backend && .venv/bin/python -m pytest

eval: $(BIN)/activate
	cd backend && .venv/bin/python -m eval.run_eval

build: frontend/node_modules
	cd frontend && npm run build

docker-up:
	docker compose up --build

docker-down:
	docker compose down
