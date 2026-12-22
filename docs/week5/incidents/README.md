# Week 5 incidents

Five deliberate failures from Task 5, in the order they were run. `TEMPLATE.md` is the record format.

| ID | Failure | Where it fails | First signal | First command |
|---|---|---|---|---|
| INC-W5-01 | Host port already in use | dockerd network setup, kernel bind refused | `docker run` error, container left in `Created` | `ss -ltnp \| grep :PORT` |
| INC-W5-02 | App bound to 127.0.0.1 in the container | Network namespace boundary | Healthy logs, but reset (published) or refused (direct) | Decode `/proc/net/tcp` in the container |
| INC-W5-03 | Model artifact missing | Application startup | `Up`, `/health` 200, `/ready` 503 | `docker logs`, then `docker exec ... ls` |
| INC-W5-04 | Invalid request payload | Request validation | HTTP 422 | Read `detail[].loc` and `type` |
| INC-W5-05 | Wrong startup command | (a) application import, (b) runc init | (a) `Exited (3)` with logs, (b) `Created`, exit 127, no logs | (a) `docker logs`, (b) `docker inspect` `.State.Error` |

Triage order used across all five: `docker ps -a` (state), `docker inspect` (State.Error, exit code, Mounts, Config),
`docker logs 2>&1`, then `journalctl -u docker -u containerd`, and `ss` or `/proc/net/tcp` for network faults.
