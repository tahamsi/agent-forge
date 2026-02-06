#!/usr/bin/env bash
set -euo pipefail

export PYTHONPATH=.
CONFIG_PATH=${CONFIG_PATH:-config/config.yaml}

uv run python -m services.gateway.main --config "$CONFIG_PATH" &
uv run python -m services.orchestrator.main --config "$CONFIG_PATH" &
uv run python -m services.deploy_controller.main --config "$CONFIG_PATH" &
uv run python -m services.rag.main --config "$CONFIG_PATH" &

wait
