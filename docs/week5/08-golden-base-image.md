# Task 8: golden base image

Date: 2026-12-25

## What was built

| Image | Dockerfile | Local image ID | Role |
|---|---|---|---|
| python-runtime-base:1.0.0 | docker/base/Dockerfile | sha256:0af373c5cc09bf690588999fdf3662502cfb808087e43a0c07b5dd3dc7d84ca9 | Approved Python runtime |
| insurance-api:t8-derived | Dockerfile | sha256:9a73182ef9a20cdbb13cf55c60b091db1b0a6266feb0dc65e8fed29622fc47bb | Claims API derivative (ML dependencies) |
| lab-derivative:1.0.0 | docker/lab/Dockerfile | sha256:0d88d1be87e2291dffe1eb715140110abf3992fc1f6cda5265a1af062818d909 | Lab derivative (packaging==26.4 only) |

Upstream Python image: python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0

The image IDs are local content hashes. Registry digests will exist only after the images are pushed to a registry, which this lab has not done.

## What is in the base and why

| Component | Why it is shared |
|---|---|
| Pinned upstream Python image | One reviewed OS and Python for every service |
| User and group 10001 | Every service runs non-root with the same identity |
| setuid and setgid bits removed | No service needs them, removing them is a base-level decision |
| PYTHONDONTWRITEBYTECODE, PYTHONUNBUFFERED, PATH with /opt/venv/bin | Same behaviour and same venv location for all derivatives |
| WORKDIR /srv, USER 10001 | Same layout and default user |
| OCI labels | Title, version and vendor |

Deliberately not in the base: scikit-learn, numpy, pandas, FastAPI, uvicorn or any pip package. Those belong to the services that use them. The base is 181 MB; the claims image adds about 485 MB of ML stack, and the lab image adds about 1 MB.

## Dependency ownership

upstream Docker Official Image (python:3.14-slim, pinned by digest)
owns: Debian packages, C library, CPython
|
v
python-runtime-base (platform team)
owns: user 10001, setuid removal, env, workdir, labels, base version
| |
v v
insurance-api (claims team) lab-derivative (lab / platform)
owns: requirements-runtime.txt, owns: requirements-lab.txt,
app code, model artifact, check_versions.py
CMD, EXPOSE


Rule: a CVE in Debian or CPython is fixed by the base owner. A CVE in a pip package is fixed by the derivative owner. A derivative never patches an OS package itself.

## Layer sharing (measured)

Base 7 layers. Lab derivative 9 layers, 7 shared. Claims derivative 10 layers, 7 shared.

## Versioning

Tags use MAJOR.MINOR.PATCH.

- PATCH: rebuilt on a newer upstream digest or an OS package fix, no behaviour change.
- MINOR: a new common component is added to the base.
- MAJOR: a change that can break derivatives, such as a new Python minor version, a different UID or a different base OS.

Derivatives reference the base by explicit version and rebuild when it changes.

## Compatibility rule

The builder stage in each derivative and the base must use the same Python image digest. The venv is built in the builder and copied into the base, so a different Python or C library can break it. Check:

    grep -ho 'python:3.14-slim@sha256:[0-9a-f]*' docker/base/Dockerfile Dockerfile docker/lab/Dockerfile | sort -u | wc -l

Expected output: 1.

## Rollback

Old versions are kept, not overwritten. If python-runtime-base:1.1.0 breaks a derivative, rebuild that derivative with GOLDEN_BASE=python-runtime-base:1.0.0 and redeploy the previous derivative image, which is still present under its own tag. Rolling back means pointing at the old immutable reference. Rebuilding on the old tag is possible only because the old base image and the pinned upstream digest still exist.

## Open points

- The base is local only. Tag overwrite is possible locally; a registry with tag immutability would stop it.
- Builder digest is repeated in three files and guarded only by the check above.
- The claims Dockerfile now builds on the base, so the earlier t7-pinned image was built from the previous Dockerfile (saved at /tmp/Dockerfile.task7, not in the repo).
