PYTHON ?= python

install:
	uv pip install -r requirements.txt || true
	uv sync

fmt:
	uv run ruff format .

lint:
	uv run ruff check .

test:
	uv run python -m pytest -q

run:
	./scripts/start_all.sh

worker:
	./scripts/start_temporal_worker.sh

check-ollama:
	uv run python -m libs.llm.ollama_client --health
