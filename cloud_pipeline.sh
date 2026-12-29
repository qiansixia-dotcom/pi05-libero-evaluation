#!/usr/bin/env bash
set -euo pipefail
DEMO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export UV_PROJECT_ENVIRONMENT="${UV_PROJECT_ENVIRONMENT:-/root/pi05-policy312-env}"
export PYTHONPATH="$DEMO_DIR/openpi/third_party/libero${PYTHONPATH:+:$PYTHONPATH}"
export LIBERO_CONFIG_PATH="${LIBERO_CONFIG_PATH:-$DEMO_DIR/libero-config}"
export CHECKPOINT="$DEMO_DIR/checkpoints/pi05_libero"
export PATH="/root/miniconda3/bin:$PATH"
cd "$DEMO_DIR"
mkdir -p logs
trap 'printf "failed_at_line_%s\n" "$LINENO" > pipeline.status' ERR
printf '%s\n' 'waiting_for_installation' > pipeline.status
for attempt in $(seq 1 720); do
    if "$UV_PROJECT_ENVIRONMENT/bin/python" -c 'import openpi, jax, lerobot' >/dev/null 2>&1 && \
       "$DEMO_DIR/openpi/examples/libero/.venv/bin/python" -c 'import torch, imageio, libero, openpi_client' >/dev/null 2>&1; then
        break
    fi
    if [[ "$attempt" == 720 ]]; then
        printf '%s\n' 'installation_timeout' > pipeline.status
        exit 1
    fi
    sleep 30
done
printf '%s\n' 'checking_gpu' > pipeline.status
"$UV_PROJECT_ENVIRONMENT/bin/python" -c 'from openpi.policies import policy_config; import jax; import jax.numpy as jnp; devices = jax.devices(); print(devices); assert any(device.platform == "gpu" for device in devices); result = jax.jit(lambda values: values @ values)(jnp.ones((64, 64))); result.block_until_ready(); print("GPU compute verified", result.devices())' > logs/gpu.log 2>&1
printf '%s\n' 'render_smoke_test' > pipeline.status
bash run_demo.sh --smoke-test --episodes 1 --output smoke-outputs > logs/smoke.log 2>&1
printf '%s\n' 'waiting_for_checkpoint' > pipeline.status
for attempt in $(seq 1 720); do
    if [[ -f "$CHECKPOINT/download_manifest.json" ]]; then
        break
    fi
    if [[ "$attempt" == 720 ]]; then
        printf '%s\n' 'checkpoint_download_timeout' > pipeline.status
        exit 1
    fi
    sleep 30
done
printf '%s\n' 'starting_policy' > pipeline.status
bash serve.sh > logs/policy.log 2>&1 &
policy_pid=$!
printf '%s\n' "$policy_pid" > policy.pid
trap 'kill "$policy_pid" 2>/dev/null || true' EXIT
for attempt in $(seq 1 240); do
    kill -0 "$policy_pid" 2>/dev/null || { printf '%s\n' 'policy_start_failed' > pipeline.status; exit 1; }
    if "$UV_PROJECT_ENVIRONMENT/bin/python" -c 'import socket; connection = socket.create_connection(("127.0.0.1", 8000), timeout=1); connection.close()' >/dev/null 2>&1; then
        break
    fi
    if [[ "$attempt" == 240 ]]; then
        printf '%s\n' 'policy_start_timeout' > pipeline.status
        exit 1
    fi
    sleep 5
done
printf '%s\n' 'running_pi05_demo' > pipeline.status
bash run_demo.sh --task-id 0 --episodes 3 > logs/demo.log 2>&1
printf '%s\n' 'completed' > pipeline.status
