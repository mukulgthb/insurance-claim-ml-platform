# API contract - Week 4 Task 4

## Endpoints
| Method | Path | Purpose |
|---|---|---|
| GET | /health | liveness: process answers (no model access) |
| GET | /ready | 200 when the model is loaded, else 503 |
| GET | /version | app and model versions |
| POST | /predict | legacy contract, unchanged |
| POST | /v1/predict | flat schema with mandatory claim_id |
| POST | /v2/predict | nested schema |

## V1 request fields
| Field | Rule |
|---|---|
| claim_id | string, 1-64 chars, A-Z a-z 0-9 _ - (my addition to the brief's "non-empty") |
| claim_amount | float > 0, <= 1,000,000, no NaN/inf |
| policy_tenure_days | int >= 1, <= 36500 (brief said non-negative; 0 is treated as invalid by decision) |
| previous_claims | int 0-50 |
| incident_delay_days | int 0-365 |

## Policies
- Types are strict: "25000" for a number returns 422 (callers must be explicit; avoids silent conversion).
- Unknown fields are forbidden: typos become visible 422 errors.
- Missing features are never defaulted: zero is a valid value, so defaulting would invent data.
- API schema vs model schema: callers see names and metadata; the model sees four numbers in fixed order. app/adapters.py is the only translation point; claim_id is never passed to the model.

## Status codes
200 ok | 404 unknown path | 405 wrong method | 422 validation (incl. malformed JSON under FastAPI defaults) | 503 model unavailable | 500 unexpected inference error.
400 vs 422: 400 = request could not be understood; 422 = understood but content invalid.

## Review answers (own words)
1. Why API and model schemas differ: ...
2. Why not default missing features to zero: ...
3. When retraining is required: new/removed/redefined features or data shift; not for claim_id, renames or versions.
4. Impact of wrong feature order: the model silently computes a wrong score; the service checks names and builds columns in fixed order.
5. 400 vs 422: see above.

## Known limitations
Training covered claim_amount 1,000-100,000, tenure <= 3,650, previous claims <= 5, delay <= 60; the API accepts wider ranges, so out-of-range inputs are extrapolated.
V2 response uses camelCase (assumption, not in the brief).
