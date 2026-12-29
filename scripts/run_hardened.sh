#!/usr/bin/env bash
# Run the claims API with the hardened run-time configuration.
# Usage: scripts/run_hardened.sh [image] [host_port]
# Env: NAME, APP_ENV, READY_TIMEOUT (seconds), DOCKER_ARGS (extra docker run flags)
set -euo pipefail

IMAGE="${1:-insurance-api:t7-pinned}"
PORT="${2:-8000}"
NAME="${NAME:-insurance-api}"
READY_TIMEOUT="${READY_TIMEOUT:-60}"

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
  ${DOCKER_ARGS:-} \
  "$IMAGE" >/dev/null

deadline=$(( SECONDS + READY_TIMEOUT ))
code=000
while [ "$SECONDS" -lt "$deadline" ]; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --connect-timeout 2 --max-time 3 \
    "http://127.0.0.1:$PORT/ready" || true)
  if [ "$code" = "200" ]; then
    echo "ready on 127.0.0.1:$PORT (status 200)"
    exit 0
  fi
  if [ "$(docker inspect -f '{{.State.Running}}' "$NAME" 2>/dev/null || true)" != "true" ]; then
    echo "container $NAME exited before becoming ready (last /ready status $code)" >&2
    docker logs "$NAME" 2>&1 | tail -n 20 >&2 || true
    exit 1
  fi
  sleep 1
done

echo "not ready within ${READY_TIMEOUT}s (last /ready status $code)" >&2
docker logs "$NAME" 2>&1 | tail -n 20 >&2 || true
exit 1
