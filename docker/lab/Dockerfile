# Lab derivative: same golden base, different dependency set, no ML libraries.
ARG PYTHON_IMAGE=python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0
ARG GOLDEN_BASE=python-runtime-base:1.0.0

FROM ${PYTHON_IMAGE} AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv --without-pip /opt/venv
COPY requirements-lab.txt .
RUN pip --python /opt/venv/bin/python install -r requirements-lab.txt

FROM ${GOLDEN_BASE}
COPY --from=builder /opt/venv /opt/venv
COPY check_versions.py .
CMD ["python", "check_versions.py"]
