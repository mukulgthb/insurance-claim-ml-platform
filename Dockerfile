# Both stages use the same base so the copied environment finds the same Python and C library.
ARG BASE_IMAGE=python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0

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

# Dedicated service account. The UID is high so it matches no account on the host.
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin app

WORKDIR /srv
COPY --from=builder /opt/venv /opt/venv
COPY app ./app
COPY artifacts ./artifacts

# No program in this image needs to run with another user's identity, so remove setuid and setgid bits.
RUN find / -xdev -type f \( -perm -4000 -o -perm -2000 \) -exec chmod a-s {} +

# Application files stay root-owned, so the service account can read and run them but not change them.
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]
