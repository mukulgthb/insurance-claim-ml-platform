# INC-W5-03: model artifact missing in the container

Date: 2026-12-22
Layer where it fails: application startup (model load), caused by the container's filesystem

## Symptom
Container `inc3`, started with an empty directory bind-mounted over `/srv/artifacts` (`-v /tmp/empty-artifacts:/srv/artifacts:ro`).
- `docker ps` showed `Up`.
- `/health` returned 200 `{"status":"healthy",...}`.
- `/ready` returned 503 `{"status":"not_ready","model_loaded":false}`.
- `/v1/predict` returned 503 `{"detail":"Model unavailable"}`.

## Detection
`/ready` returning 503 while the container was `Up` and `/health` returned 200.

## Evidence
- `docker logs`: `ERROR:claims-api:Model unavailable: Model artifact not found: /srv/artifacts/model.joblib. Run: python -m training.train`,
  followed by `Application startup complete`.
- `docker exec inc3 ls -la /srv/artifacts`: an empty directory owned by 1000:1000.
- `docker inspect -f '{{json .Mounts}}'`: a bind mount from `/tmp/empty-artifacts` to `/srv/artifacts`, read-only.

## Root cause
The model file was not at the path the application reads (`/srv/artifacts/model.joblib`). The bind mount hid the copy that the image holds at that path.
The app is designed to start without a model and report it, so the process stayed alive and the fault appeared only on `/ready` and the prediction endpoints.

## Fix
Remove the mount, or mount a directory that contains the trusted `model.joblib`. Verified with `api-t2`, which uses the image's own copy.

## Verification
`api-t2` returns 200 on `/ready` with `synthetic-claims-v1`, the same checksum as the host
(`77deae2ccf33ca8a6e04a49c9f6ba87ac569ce552f4bf1e358bdfdc303f74a31`), and the same prediction as the systemd service.

## Prevention
- `artifacts/` is ignored by git, so a clean checkout has no model. Build from a source that has the artifact, and fail the build if it is missing.
- Add a smoke test that calls `/ready` and a prediction after starting the container.
- Add a container `HEALTHCHECK` on `/ready`, so Docker itself reports the state.
- Do not mount over application paths unless it is intended.

## Wrong hypotheses and failed attempts
- I first answered that `/ready` would be OK. It returned 503, because readiness depends on the model being loaded. I later gave the right answer for the Kubernetes probes, which conflicted with my earlier one.

## What to check first next time
1. `docker ps` shows only that the process is alive, so call `/ready` as well.
2. `docker logs 2>&1 | grep -i error` for the load error and the path it expected.
3. `docker exec ... ls -la <path>` and `docker inspect -f '{{json .Mounts}}'` to see what is at the path and whether a mount hides it.
