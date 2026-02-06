#!/usr/bin/env bash
set -euo pipefail

export PYTHONPATH=.
CONFIG_PATH=${CONFIG_PATH:-config/config.yaml}

uv run python -m libs.temporal.worker --config "$CONFIG_PATH"
