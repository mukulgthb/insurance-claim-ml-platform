# Synthetic Insurance Claims Model-Serving Platform

A Phase 0 educational project demonstrating synthetic model training,
artifact persistence, and local REST inference.

## Purpose and Safety

The model estimates whether a synthetic insurance claim should be
routed for manual review. It is not a fraud detector, underwriting
system, or production insurance decision tool.

Only locally generated synthetic data is used. No employer code,
configurations, customer records, model artifacts, or proprietary
architecture diagrams are included.

The API is unauthenticated and must remain bound to localhost.

## Tested Environment

- Ubuntu on AWS EC2, driven from bash
- Python 3.14.11 inside the container image, Python 3.14.5 in the local venv
- Base image python:3.14-slim, pinned by digest
- Resolved package versions: requirements-lock.txt

The container workflow is validated on linux/amd64. The earlier Windows Git Bash
instructions no longer describe how this repository is built or run.

## Repository Structure

```text
app/            FastAPI application and model-loading code
training/       Synthetic data generation and training
artifacts/      Generated locally; model files excluded from Git
docs/           Architecture, lifecycle, reasoning, and reflection
docs/evidence/  Execution output, requests, responses, and images
tests/          Automated API tests
```

## Setup — Linux

From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate

python -m pip install --only-binary=:all: -r requirements-lock.txt
python -m pip check
```

## Train

```bash
python -m training.train
```

Training generates:

- artifacts/model.joblib
- artifacts/metadata.json

The script creates 2,000 synthetic examples and splits them into
1,600 training rows and 400 held-out test rows.

The artifact contains a fitted StandardScaler and LogisticRegression
Pipeline, plus metadata.

Recorded synthetic evaluation:

- Accuracy: 0.80
- ROC AUC: approximately 0.8258

These results do not establish usefulness on real insurance data.

## Run the API

Train first, then run:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The application loads the trusted model artifact during startup.
It does not train or reload the artifact on each request.

If the artifact is missing, startup fails. Run training to create it.

## Build the container image

The model artifact is excluded from Git, so a fresh clone has no model. Train it first
(python -m training.train) or copy a trusted model.joblib into artifacts/, then verify it:

```bash
sha256sum artifacts/model.joblib
```

The trusted synthetic model hashes to
77deae2ccf33ca8a6e04a49c9f6ba87ac569ce552f4bf1e358bdfdc303f74a31

Build the shared runtime base once, then the service image on top of it:

```bash
sudo docker build -f docker/base/Dockerfile -t python-runtime-base:1.0.0 .
sudo docker build --build-arg GOLDEN_BASE=python-runtime-base:1.0.0 -t insurance-api:task1-candidate .
```

If the user is not in the docker group, prefix both with sudo.

Confirm the baked artifact is the trusted one:

```bash
sudo docker run --rm insurance-api:task1-candidate sha256sum /srv/artifacts/model.joblib
```

The value must match the checksum above. The container carries its own copy, so this
reads the image rather than the working tree.

## Interactive Documentation

Open http://127.0.0.1:8000/docs while the server is running.

## Example Requests

Run these from another terminal.

### Health

```bash
curl -i http://127.0.0.1:8000/health
```

Expected: HTTP 200 with loaded-model status and version.

### Valid Prediction

```bash
curl -i \
  -X POST http://127.0.0.1:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{
    "claim_amount": 25000,
    "policy_tenure_days": 400,
    "previous_claims": 1,
    "incident_delay_days": 3
  }'
```

Expected: HTTP 200.

Recorded result for this input:

```json
{
  "model_version": "synthetic-claims-v1",
  "requires_manual_review": false,
  "review_probability": 0.2249527593193222
}
```

### Invalid Prediction

```bash
curl -i \
  -X POST http://127.0.0.1:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{
    "claim_amount": -500,
    "policy_tenure_days": 400,
    "previous_claims": 1,
    "incident_delay_days": 3
  }'
```

Expected: HTTP 422 with a validation error for claim_amount.

## Tests

Generate the artifact first, then run:

```bash
python -m pytest -v tests/test_api.py
```

Recorded result: 12 passed, 1 dependency deprecation warning.

Tests cover health, valid and invalid input, agreement with direct
inference, key ordering, model reuse, and latency headers.

## Architecture and Walkthrough

- [Architecture notes](docs/architecture.md)
- [One-page architecture](docs/evidence/architecture.svg)
- [Model lifecycle](docs/model-lifecycle.md)
- [Design reasoning](docs/design-reasoning.md)
- [Two-minute walkthrough](docs/walkthrough.md)
- [Self-assessment](docs/reflection.md)

Requests, responses, training output, and test output are in
docs/evidence/.

## Limitations

- Synthetic data only; no real-world model validation.
- No authentication or remote deployment.
- No production availability guarantee or monitoring platform.
- Model version is a descriptive label, not an immutable registry.
- Retraining overwrites the local artifact.
- Some accepted API ranges extend beyond the training ranges.
- Request timing is server-side, not network round-trip latency.
- A Starlette TestClient deprecation warning was observed.

## Artifact Security

Load only the artifact generated by the trusted local training script.
Do not load untrusted joblib artifacts.

Use the recorded dependency environment for training and serving.
Generated model artifacts are intentionally excluded from Git.

## Week 4: service reliability, networking, TLS and versioned API
- Prerequisites: Ubuntu, Python venv from requirements-lock.txt, trained artifact (python -m training.train).
- Deployment: deployment/systemd/insurance-api.service, config in /etc/insurance-api/insurance-api.env (see .env.example); sudo systemctl daemon-reload && sudo systemctl enable --now insurance-api.
- API: GET /health, /ready, /version; POST /predict (legacy), /v1/predict, /v2/predict. Example:
  curl -X POST http://127.0.0.1:8000/v1/predict -H 'Content-Type: application/json' -d '{"claim_id":"CLM-1001","claim_amount":25000,"policy_tenure_days":365,"previous_claims":2,"incident_delay_days":5}'
- Monitoring: python scripts/health_monitor.py (see docs/monitoring.md).
- Tests: python -m pytest -v
- Troubleshooting: docs/linux-service-management.md, docs/network-troubleshooting.md, docs/tls-and-mtls.md, docs/incidents/.
- Known limitations: synthetic data only; API ranges wider than training ranges; lab TLS keys are never committed; case-study cells marked unverified.
