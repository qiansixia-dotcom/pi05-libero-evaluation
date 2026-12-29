#!/usr/bin/env bash
set -euo pipefail
DEMO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DEMO_DIR"
printf '\nPipeline: '
cat pipeline.status 2>/dev/null || printf 'not started\n'
printf '\nCheckpoint disk use:\n'
du -sh checkpoints 2>/dev/null || true
printf '\nLatest installation messages:\n'
for logfile in install-policy312.log install-lerobot.log logs/gpu.log logs/smoke.log logs/policy.log logs/demo.log; do
    if [[ -f "$logfile" ]]; then
        printf '\n--- %s ---\n' "$logfile"
        tail -n 6 "$logfile"
    fi
done
printf '\nDisk space:\n'
df -h . /
