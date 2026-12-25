# Task 10: patch and rebuild

Date: 2026-12-25
Scope: claims image insurance-api. Scans use the Trivy database downloaded 2026-12-25 11:17 UTC, for both before and after, so the image is the only variable.

## The finding that was fixed

| Field | Value |
|---|---|
| CVE | CVE-2026-126360 |
| Package | opentelemetry-api |
| Installed / fixed | 1.45.1 / 1.45.2 |
| Severity | MEDIUM |
| Origin | Claims venv layer. Transitive dependency required by fastapi, not in requirements.txt |
| Owner | Claims team |

## Change

requirements-runtime.txt and requirements-lock.txt: opentelemetry-api==1.45.1 changed to opentelemetry-api==1.45.2. No other line changed. The pip resolver reported no conflict with fastapi 0.143.1 or any other package when installing.

## Before and after

| | Before (insurance-api:t8-derived, also tagged before-otel-1.45.1) | After (insurance-api:t10-patched) |
|---|---|---|
| Image ID | sha256:9a73182ef9a20cdbb13cf55c60b091db1b0a6266feb0dc65e8fed29622fc47bb | sha256:b86f066ded4ce8208ef3992767e500746ebad9e3e175bc01f2cac98c9746748b |
| Trivy total findings | 237 | 236 |
| Fixable findings | 4 (setuptools x3, opentelemetry-api) | 3 (setuptools x3) |
| opentelemetry-api finding | present | absent |
| Prediction for CLM-1001 | 0.3304143647147481 | 0.3304143647147481 |
| Readiness | 6 seconds | 6 seconds |
| Installed version in container | 1.45.1 | 1.45.2 (checked with importlib.metadata inside the running container) |

Reports: docs/week5/security/scans/claims.trivy.json (before) and claims-patched.trivy.json (after).

## Rollback references

Old: insurance-api:before-otel-1.45.1, ID sha256:9a73182e...47bb.
New: insurance-api:t10-patched, ID sha256:b86f066d...748b.

To roll back, start the old image with the same run script:

    sudo scripts/run_hardened.sh insurance-api:before-otel-1.45.1 18097

This command has not been run in the lab. Rolling back depends on the old image still being on the host, so old images are kept until the patched one has been accepted.

## Why updating a base tag does not patch existing images or containers

A tag is a movable label that points at an image ID. An image is made of layers that are fixed when it is built. A derivative image contains the base layers that existed at the time of its build, so a new base under the same tag does not alter it. A running container was created from one specific image ID, and it keeps using it. This was shown here: after the patched image was built, the running container still reported the old image ID until it was replaced by a new container.

Therefore a base update needs three explicit steps: rebuild every derivative on the new base, rescan, and replace the running containers.

## Findings that remain, with mitigation and escalation

| Finding | Status | Action | Owner |
|---|---|---|---|
| 233 Debian findings (53 HIGH, 74 MEDIUM, 68 LOW, 38 UNKNOWN) | No fixed version published, so rebuilding cannot fix them | Mitigation in place: non-root user, no capabilities, no-new-privileges, read-only root, memory and pid limits, localhost-only publishing. Rescan after every rebuild. Move to a newer upstream digest when Debian ships fixes | Platform team |
| setuptools x3 (HIGH, MEDIUM, LOW) | Reported by Trivy, not present in the image (no file, import fails). Cause of the report unknown | Document as unconfirmed. Re-check when the upstream digest changes | Platform team |

No deliberately vulnerable image was created or deployed. The patched change was a real finding from a real scan.
