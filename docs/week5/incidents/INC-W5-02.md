# INC-W5-02: application bound to loopback inside the container

Date: 2026-12-22
Layer where it fails: network namespace boundary (application bind address)

## Symptom
Container `api-loop`, started with `--host 127.0.0.1 --port 8000` and published as `127.0.0.1:18081:8000`.
- Through the published port: `curl: (56) Recv failure: Connection reset by peer`.
- Directly at the container address: `curl: (7) Failed to connect to 172.17.0.3 port 8000`.
- `docker ps` showed the container as `Up`, and the logs showed a normal startup.

## Detection
The mismatch between healthy logs and an unreachable service.

## Evidence
- `docker logs`: `Model loaded successfully`, `Application startup complete`, `Uvicorn running on http://127.0.0.1:8000`.
- From inside the container, Python's `urlopen('http://127.0.0.1:8000/health')` returned `{"status":"healthy",...}`. The app is alive.
- Listening sockets read from `/proc/net/tcp` (state 0A) inside the container:
  `api-loop` listened on `127.0.0.1:8000`. The working container `api-t2` listened on `0.0.0.0:8000`.
- The name `api-loop` was already in use when I ran the block a second time (`Conflict. The container name ... is already in use`).
  The checks ran against the container that already existed, which had the same loopback configuration.

## Root cause
Inside a container, 127.0.0.1 is the container's own loopback interface. Traffic from the published port arrives on the container's eth0.
An app that listens only on 127.0.0.1 never receives it.

Two different errors come from the one cause. A direct connection is refused because no socket listens on the container's eth0 address.
Through the published port, docker-proxy accepts the connection on the host, fails to reach the container, and closes the connection, so the client sees a reset.

## Fix
Start uvicorn with `--host 0.0.0.0`, as the `CMD` in the `Dockerfile` does. Exposure is controlled by the publish flag
(`-p 127.0.0.1:18080:8000`), not by the bind address.

## Verification
`api-t2` listens on `0.0.0.0:8000` and answers `/ready` and the prediction endpoints with the same results as the systemd service (`evidence/task2-parity.txt`).

## Prevention
- Keep the bind address in the image's `CMD`.
- Run a smoke test against the published port from outside the container. A check that runs inside the container on 127.0.0.1 would pass here and hide the fault.

## Wrong hypotheses and failed attempts
- I predicted that the published port would pass the request through. It reset the connection, because docker-proxy depends on the container's eth0, not its loopback.
- I did not predict that the two curl errors would differ. They do, and the difference points at which hop failed.

## What to check first next time
1. `docker logs`: note the address uvicorn reports.
2. Decode `/proc/net/tcp` inside the container to see the real listening addresses. The slim image has no `ss` or `curl`.
3. Compare the direct container address with the published port.
