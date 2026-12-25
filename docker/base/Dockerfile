# Golden Python runtime base. Owner: platform team.
# Contains only what every service shares. No pip packages, no ML libraries.
ARG PYTHON_IMAGE=python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0
FROM ${PYTHON_IMAGE}

LABEL org.opencontainers.image.title="python-runtime-base" \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.vendor="platform-team"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:${PATH}"

# Shared non-root identity. Application files stay root-owned.
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin app \
 && find / -xdev -type f \( -perm -4000 -o -perm -2000 \) -exec chmod a-s {} +

WORKDIR /srv
USER 10001:10001
