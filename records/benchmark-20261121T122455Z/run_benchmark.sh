#!/usr/bin/env bash
set -euo pipefail
DEMO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DEMO_DIR"
policy_pid="$(cat benchmark-policy.pid)"
trap 'kill "$policy_pid" 2>/dev/null || true' EXIT
export PYTHONPATH="$DEMO_DIR/openpi/third_party/libero${PYTHONPATH:+:$PYTHONPATH}"
export LIBERO_CONFIG_PATH="$DEMO_DIR/libero-config"
ready=0
for attempt in $(seq 1 120); do
    kill -0 "$policy_pid" 2>/dev/null || { echo 'Model server exited'; exit 1; }
    if "$DEMO_DIR/openpi/examples/libero/.venv/bin/python" -c 'from openpi_client.websocket_client_policy import WebsocketClientPolicy; client = WebsocketClientPolicy("127.0.0.1", 8000); print(client.get_server_metadata())' > logs/benchmark-ready.log 2>&1; then
        ready=1
        break
    fi
    sleep 5
done
[[ "$ready" == 1 ]] || { echo 'Model server not ready'; exit 1; }
exec_python="/root/miniconda3/bin/python"
"$exec_python" benchmark.py "${1:?Provide a new output directory}"
