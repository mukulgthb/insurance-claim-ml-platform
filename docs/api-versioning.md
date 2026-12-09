# API versioning - Week 4 Task 5
- /predict (legacy), /v1/predict (flat), /v2/predict (nested) all call ModelService.predict through adapters; no duplicated inference logic and no retraining.
- Tests: tests/test_v1_v2_contract.py (equivalence of legacy, V1, V2; invalid fields; Swagger lists all paths).
## Review answers (own words)
- Breaking change: a change that makes previously valid requests or responses fail or mean something else (required field added, field removed or renamed, type tightened).
- Is adding an optional field always compatible? Not here: extra="forbid" rejects it for strict old clients on request; on responses, strict consumers can break too.
- Deprecating V1: announce, mark in docs/Swagger, add Deprecation/Sunset headers, measure traffic, migrate consumers, then remove.
- Contract tests: encode the agreed shape so a change that breaks a consumer fails CI before release.
