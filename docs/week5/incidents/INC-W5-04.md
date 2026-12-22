# INC-W5-04: requests rejected with HTTP 422

Date: 2026-12-22
Layer where it fails: request validation in the application (FastAPI and pydantic). The container and network are fine.

## Symptom
Prediction requests returned HTTP 422 with a `detail` list. Nothing else was wrong: `/ready` returned 200 and the container stayed `Up`.

First seen by accident in Task 1. The saved `evidence/task1-api-baseline.txt` has `/predict` and `/v1/predict` returning 422, because the request body used
`days_to_report`, and the contract requires `incident_delay_days` (and forbids extra fields).

## Detection
HTTP status 422 on the client, and `status=422` lines in `docker logs`.

## Evidence
Five deliberate bad requests to `/v1/predict` on the container (port 18080). All returned 422:

| Request | Error type |
|---|---|
| missing `policy_tenure_days`, `previous_claims`, `incident_delay_days` | `missing` (all three listed) |
| `"claim_amount":"lots"` | `float_type` |
| truncated JSON `{"claim_amount":` | `json_invalid`, position 16 |
| valid JSON sent as `Content-Type: text/plain` | `model_attributes_type` |
| `claim_amount: -1` | `greater_than` (must be above 0) |

- After the five requests, `/ready` returned 200 and `docker ps` showed the container `Up 2 hours`.
- `docker logs` recorded each request with `status=422` and its duration, but not the reason or the payload.

## Root cause
The request did not satisfy the API contract. The input was rejected before the model was called, so no state changed and no prediction was produced.

## Fix
Correct the request: use the field names, types and limits from `docs/api-contract.md` and send `Content-Type: application/json`.
For the Task 1 baseline, the corrected body (with `incident_delay_days`) is in `evidence/task2-parity.txt`.

## Verification
The same corrected input returned HTTP 200 and 0.3304143647147481 on both the systemd service and the container.

## Prevention
- Generate request bodies from the contract instead of typing them.
- Check that a saved baseline contains successful responses before relying on it.
- Keep health and readiness checks independent of prediction input.
- Consider trimming the echoed `input` in validation errors if claims data is sensitive, and logging a request ID so a client complaint can be traced.

## Wrong hypotheses and failed attempts
- The field name `days_to_report` in my Task 1 request body was a guess. I saved the two 422 responses into the baseline file and did not notice until the review.
  The pushed file stays as it is, and `task2-parity.txt` holds the valid comparison.

## What to check first next time
1. Read the `detail` list: `loc` names the field and `type` names the rule.
2. Confirm the container is healthy with `/ready` before suspecting infrastructure.
3. Compare the request with `docs/api-contract.md`.
