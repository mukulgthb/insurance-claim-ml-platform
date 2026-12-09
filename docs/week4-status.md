# Week 4 status
| Task | Status | Notes |
|---|---|---|
| 1 systemd | Done | scenarios in docs/evidence/week4-systemd-*.txt; SSH-disconnect evidence: (update); HTTP-500-process-alive reproduced in tests only |
| 2 networking | Done | week4-network-*.txt |
| 3 TLS/mTLS | Done | labs A-C, sanitised case study cells marked unverified |
| 4 API contract | Done | 55 tests passing |
| 5 versioning (P1) | Done | /v1 and /v2 |
| 6 health/readiness | Done | live model-unavailable test |
| 7 monitoring (P1) | Done | |
| 8 incidents | Done (drafts to refine) | INC-001..007 |
| 9 docs | In progress | README, architecture update |
## Open questions for mentor
1. Confirm APP_HOST as a fourth variable.
2. policy_tenure_days = 0 invalid (deviates from brief).
3. /health now liveness-only; old body changed.
4. Should API ranges be tightened to training ranges?
5. Bad LOG_LEVEL: crash (current, Uvicorn rejects) vs fall back to INFO.
