# Week 5, Task 2: Containerize the API

Evidence: `docs/week5/evidence/task2-parity.txt`.

## 1. Correction to the Task 1 baseline

`evidence/task1-api-baseline.txt` holds the right /health, /ready and /version responses
and the model checksum. Its /predict and /v1/predict calls returned HTTP 422, because the
request body used `days_to_report`, and the contract requires `incident_delay_days`.
That file was already pushed, so it is left as is. The valid comparison is
`evidence/task2-parity.txt`, which uses the correct body.

## 2. What was built

Files: `Dockerfile` and `.dockerignore` in the repository root.

| Instruction | Purpose |
|---|---|
| `FROM python:3.14-slim` | Base. Resolved at build time to digest `sha256:f184ac0582d6fbb935f7398493e0e2dc0a378afb0ee0ce9fe9cf42529e419f76` (Python 3.14.11). |
| `ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1` | No .pyc files in layers. Logs go to stdout immediately. |
| `WORKDIR /srv` | The app package and artifacts sit side by side, because `app/model.py` finds the model at `<parent of app>/artifacts/model.joblib`. |
| `COPY requirements-lock.txt .` then `RUN pip install --no-cache-dir -r ...` | Exact versions from the lock file, installed before the app code so this layer is reused when only code changes. |
| `COPY app ./app`, `COPY artifacts ./artifacts` | Application code and the trusted model artifact. The container does not train. |
| `EXPOSE 8000` | Documentation only. It does not publish a port. |
| `CMD [...]` (exec form) | `python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --log-level info`. Exec form makes uvicorn PID 1, with no shell in between. |

`.dockerignore` excludes `.git`, `.venv`, caches, tests, docs, scripts, `.env*` and the Docker files.
It deliberately does not exclude `artifacts/`, even though `.gitignore` does, because the
image needs the model and the model is not in git.

## 3. Why the app binds to 0.0.0.0

Inside a container, 127.0.0.1 is the container's own loopback. Published traffic arrives on
the container's eth0. An app bound to 127.0.0.1 never sees it. Test: with
`--host 127.0.0.1`, the container logged a normal startup, but a request through the published
port failed with "Connection reset by peer", because docker-proxy was refused by the app and
closed the client connection. With 0.0.0.0, the app answered both through the published port
and directly on the container's address (172.17.0.2:8000).

## 4. Run configuration

docker run -d --name api-t2 -p 127.0.0.1:18080:8000
-e APP_ENV=development -e LOG_LEVEL=info insurance-api:v1-week5


- Host port 18080, loopback only, because the systemd service still owns 8000.
- Configuration is passed with `-e`, not baked into the image. A first run without `APP_ENV` logged
  `environment=unset`, while systemd loads `development` from `/etc/insurance-api/insurance-api.env`.

## 5. Result

| Check | systemd (8000) | container (18080) |
|---|---|---|
| /ready, /version | 200, model synthetic-claims-v1, app 0.2.0 | same |
| /predict, claim input as in evidence | 200, 0.3304143647147481 | same |
| /v1/predict | 200, 0.3304143647147481 | same |
| model.joblib sha256 | 77deae2c...f74a31 | same |

Python differs (host 3.14.4, image 3.14.11). Library versions are identical because both come
from the lock file. Predictions are equal for the tested inputs.

Not tested: /v2/predict.

## 6. Build facts

- Build time 63.5 s on a 2 vCPU, 908 MiB host with 2 GB swap. pip install took 31.5 s, layer export 31.0 s.
- Build context 12.79 kB, which shows `.dockerignore` working.
- Image: 691 MB unpacked disk usage, 158 MB compressed content. The pip layer is 398 MB. The app and model layers are 32.8 kB and 20.5 kB.
- BuildKit added a provenance attestation, so the image ID is a manifest list digest.

## 7. Known gaps, planned for later tasks

- The process runs as root (`uid=0`), and Docker uses no user namespace, so it is root on the host (Task 7).
- The image includes dev dependencies from the lock file (pytest and similar), hence the size (Task 6).
- The base tag is movable. The digest is recorded here, and the final image should pin it (Task 7).
- No health check and no restart policy yet.
- Stop behaviour and signal handling are tested in Task 4.
