#!/usr/bin/env bash
set -euo pipefail
DEMO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OPENPI_DIR="${OPENPI_DIR:-$DEMO_DIR/openpi}"
OPENPI_COMMIT=215abfb217dbac7d5f1273282331b9b1866c0479
export UV_PROJECT_ENVIRONMENT="${UV_PROJECT_ENVIRONMENT:-$DEMO_DIR/.venv-policy}"
export GIT_LFS_SKIP_SMUDGE=1
export UV_LINK_MODE=copy
command -v uv >/dev/null || { echo 'Install uv first: python -m pip install uv'; exit 1; }
if [[ ! -d "$OPENPI_DIR" ]]; then
    git clone https://github.com/Physical-Intelligence/openpi.git "$OPENPI_DIR"
    git -C "$OPENPI_DIR" checkout "$OPENPI_COMMIT"
fi
[[ "$(git -C "$OPENPI_DIR" rev-parse HEAD)" == "$OPENPI_COMMIT" ]] || { echo 'Unexpected OpenPI version; refusing to modify existing checkout'; exit 1; }
git -C "$OPENPI_DIR" submodule update --init third_party/libero
cd "$OPENPI_DIR"
uv sync --frozen --no-dev --no-install-package lerobot --python "${POLICY_PYTHON:-3.11}"
uv pip install --python "$UV_PROJECT_ENVIRONMENT/bin/python" --no-deps https://codeload.github.com/huggingface/lerobot/tar.gz/0cf864870cf29f4738d3ade893e6fd13fbd7cdb5
uv venv --python 3.8 examples/libero/.venv
uv pip sync --python examples/libero/.venv/bin/python examples/libero/requirements.txt third_party/libero/requirements.txt --extra-index-url https://download.pytorch.org/whl/cu113 --index-strategy=unsafe-best-match
uv pip install --python examples/libero/.venv/bin/python -e packages/openpi-client
uv pip install --python examples/libero/.venv/bin/python --no-deps -e third_party/libero
export LIBERO_CONFIG_PATH="${LIBERO_CONFIG_PATH:-$DEMO_DIR/libero-config}"
mkdir -p "$LIBERO_CONFIG_PATH"
cat > "$LIBERO_CONFIG_PATH/config.yaml" <<EOF
benchmark_root: $OPENPI_DIR/third_party/libero/libero/libero
bddl_files: $OPENPI_DIR/third_party/libero/libero/libero/bddl_files
init_states: $OPENPI_DIR/third_party/libero/libero/libero/init_files
datasets: $OPENPI_DIR/third_party/libero/libero/datasets
assets: $OPENPI_DIR/third_party/libero/libero/libero/assets
EOF
echo 'Ready. Start serve.sh in one terminal and run_demo.sh in another.'
