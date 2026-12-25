#!/usr/bin/env bash
# Run the claims API with the hardened run-time configuration.
# Usage: scripts/run_hardened.sh [image] [host_port]
set -euo pipefail

IMAGE="${1:-insurance-api:t7-pinned}"
PORT="${2:-8000}"
NAME="${NAME:-insurance-api}"

docker rm -f "$NAME" >/dev/null 2>&1 || true

docker run -d --name "$NAME" \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --memory 512m --memory-swap 512m \
  --pids-limit 100 \
  --cpus 1 \
  --init \
  --restart unless-stopped \
  -p 127.0.0.1:"$PORT":8000 \
  -e APP_ENV="${APP_ENV:-development}" \
  "$IMAGE" >/dev/null

for i in $(seq 1 30); do
  if curl -sf "http://127.0.0.1:$PORT/health" >/dev/null; then
    echo "ready after ${i}s on 127.0.0.1:$PORT"
    exit 0
  fi
  sleep 1
done
echo "not ready after 30s" >&2
docker logs "$NAME" 2>&1 | tail -n 20 >&2
exit 1
