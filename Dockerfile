# Claims API image, derived from the golden Python runtime base.
# Builder and base must use the same Python image digest so the copied venv matches.
ARG PYTHON_IMAGE=python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0
ARG GOLDEN_BASE=python-runtime-base:1.0.0

# Stage 1: install the runtime packages into a virtual environment.
FROM ${PYTHON_IMAGE} AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv --without-pip /opt/venv
COPY requirements-runtime.txt .
RUN pip --python /opt/venv/bin/python install -r requirements-runtime.txt

# Stage 2: golden base plus the claims-specific parts only.
FROM ${GOLDEN_BASE}
COPY --from=builder /opt/venv /opt/venv
COPY app ./app
COPY artifacts ./artifacts
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]
