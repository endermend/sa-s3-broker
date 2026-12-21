#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(docker info --format '{{.CgroupVersion}}')" == 2 ]] || exit 1
compose=(docker compose -p broker-lab --env-file lab.defaults -f docker-compose.yaml -f compose.lab.yaml)
export LAB_MEMORY_LIMIT=1g
"${compose[@]}" up -d --build --wait --wait-timeout 120 --force-recreate backend
docker stats --no-stream backend
base=$(python3 - <<'PY'
import math
import sys
import time
sys.path.insert(0, "scripts")
from verify_lab import health, workers

if len(workers()) != 3:
    raise SystemExit("Expected three workers")
time.sleep(10)
samples = []
for _ in range(5):
    samples.append(health()["cgroup_memory_current_mb"])
    time.sleep(1)
print("Idle MiB:", samples, file=sys.stderr)
print(math.ceil(sorted(samples)[2]))
PY
)
export LAB_MEMORY_LIMIT="$((base + 40))m"
echo "Idle: ${base} MiB, limit: $LAB_MEMORY_LIMIT"
"${compose[@]}" up -d --no-deps --force-recreate --wait --wait-timeout 120 backend
python3 -c 'import sys; sys.path.insert(0,"scripts"); from verify_lab import health; print(health())'
