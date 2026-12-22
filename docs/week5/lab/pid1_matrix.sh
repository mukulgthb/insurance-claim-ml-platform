#!/usr/bin/env bash
# Compare how the same API behaves under four ways of starting it.
# Needs: sudo docker, python3, and the images insurance-api:v1-week5 and insurance-api:shell-form.
# Nothing is published, so it cannot collide with the systemd service on port 8000.

APP_CMD='exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --log-level info'

run_case() {
  local name=$1 image=$2 extra=$3
  shift 3
  sudo docker rm -f "$name" >/dev/null 2>&1
  sudo docker run -d --name "$name" -e APP_ENV=development $extra "$image" "$@" >/dev/null
  sleep 4
  echo "=== $name  (image=$image extra='$extra' cmd='$*')"
  echo "PID 1 cmdline : $(sudo docker exec "$name" cat /proc/1/cmdline | tr '\0' ' ')"
  echo "process count : $(sudo docker top "$name" | tail -n +2 | wc -l)"
  sudo docker exec "$name" grep SigCgt /proc/1/status | python3 -c "import sys; m=int(sys.stdin.read().split()[1],16); print('PID 1 SigCgt  :', hex(m), '| SIGTERM caught:', bool(m & (1<<14)))"
  local s e
  s=$(date +%s.%N)
  sudo docker stop "$name" >/dev/null
  e=$(date +%s.%N)
  python3 -c "print('stop seconds  :', round($e - $s, 2))"
  echo "exit code     : $(sudo docker inspect "$name" -f '{{.State.ExitCode}}')"
  echo "shutdown lines: $(sudo docker logs "$name" 2>&1 | grep -c 'Shutting down model service')  (1 means the app ran its shutdown hook)"
  sudo docker rm "$name" >/dev/null
  echo
}

date -u
run_case exec-form   insurance-api:v1-week5   ""
run_case shell-form  insurance-api:shell-form ""
run_case shell-exec  insurance-api:shell-form "" /bin/sh -c "$APP_CMD"
run_case shell-init  insurance-api:shell-form "--init"
