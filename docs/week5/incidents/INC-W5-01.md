# INC-W5-01: container fails to start, host port already in use

Date: 2026-12-22
Layer where it fails: dockerd network setup (kernel bind refused), at container start

## Symptom
`docker run -d --name inc1 -p 127.0.0.1:8000:8000 ... insurance-api:v1-week5` printed a container ID, then:

    docker: Error response from daemon: failed to set up container networking: driver failed programming
    external connectivity on endpoint inc1 (...): failed to bind host port 127.0.0.1:8000/tcp: address already in use

The container was left in state `Created`.

## Detection
The error from `docker run` itself. `docker ps -a` showed `inc1` as `Created`, and `docker inspect` gave
`Status=created ExitCode=128` with the same error text in `.State.Error`.

## Evidence
- `ss -ltnp | grep :8000`: `127.0.0.1:8000`, owned by `python`, pid 608. That is the systemd service `insurance-api`.
- `systemctl is-active insurance-api` returned `active`, and `/health` returned HTTP 200. The existing service was not affected.
- `journalctl -u docker`: `Failed to allocate port ... address already in use`, then
  `Handler for POST /v1.52/containers/<id>/start returned error`. The failing call is `/start`. Creation had already succeeded.
- A second conflict, publishing on 18080 while container `api-t2` held it, gave a different message:
  `Bind for 127.0.0.1:18080 failed: port is already allocated`. That one comes from Docker's own port allocation.
  `inc1b` was also left in state `Created`.

## Root cause
Two listeners cannot share the same host address and port. The systemd service already listens on 127.0.0.1:8000,
and the container asked for the same one. The kernel refused the bind, and dockerd reported it.

## Fix
Publish the container on a free host port (`-p 127.0.0.1:18080:8000`), and remove the leftover container with `docker rm -f inc1`.

## Verification
The container on 18080 returned HTTP 200 on `/ready` and the same predictions as the systemd service (`evidence/task2-parity.txt`).

## Prevention
Check `ss -ltnp` before publishing a port. Reserve the systemd port for the service and document the container port in the README.
Remove containers that failed to start (`docker ps -a --filter status=created`), since they keep a name and a writable layer.

## Wrong hypotheses and failed attempts
- I expected the container would not exist after the failure. It did: `docker run` creates the container first and then starts it,
  and only the start failed. It stayed in `Created` until removed.
- I identified the failing layer as dockerd. That was close: dockerd reported the error, and the kernel's `bind()` refused it.

## What to check first next time
1. Read the full error: "address already in use" means a process outside Docker holds the port, "port is already allocated" means another container does.
2. `ss -ltnp | grep :PORT` to name the owner.
3. `docker ps -a` and `docker port` for container owners.
