#!/usr/bin/env bash
set -euo pipefail
DEMO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OPENPI_DIR="${OPENPI_DIR:-$DEMO_DIR/openpi}"
export OPENPI_DATA_HOME="${OPENPI_DATA_HOME:-$DEMO_DIR/model-cache}"
export XLA_PYTHON_CLIENT_MEM_FRACTION="${XLA_PYTHON_CLIENT_MEM_FRACTION:-0.5}"
export UV_PROJECT_ENVIRONMENT="${UV_PROJECT_ENVIRONMENT:-$DEMO_DIR/.venv-policy}"
cd "$OPENPI_DIR"
exec uv run --no-sync scripts/serve_policy.py --port "${PORT:-8000}" policy:checkpoint --policy.config pi05_libero --policy.dir "${CHECKPOINT:-gs://openpi-assets/checkpoints/pi05_libero}"
