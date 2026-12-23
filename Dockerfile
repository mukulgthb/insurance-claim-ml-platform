# Both stages use the same base so the copied environment finds the same Python and C library.
ARG BASE_IMAGE=python:3.14-slim

# Stage 1: install the runtime packages into a virtual environment.
FROM ${BASE_IMAGE} AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv --without-pip /opt/venv
COPY requirements-runtime.txt .
RUN pip --python /opt/venv/bin/python install -r requirements-runtime.txt

# Stage 2: the image that ships. Only the finished environment is copied from stage 1.
FROM ${BASE_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"
WORKDIR /srv
COPY --from=builder /opt/venv /opt/venv
COPY app ./app
COPY artifacts ./artifacts
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]
