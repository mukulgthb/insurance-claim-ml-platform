"""Adapters: convert validated API requests into the model's feature dict.
This is the only place that knows the model's feature names and order."""
from app.schemas import ClaimRequestV1, ClaimRequestV2

FEATURE_ORDER = (
    "claim_amount",
    "policy_tenure_days",
    "previous_claims",
    "incident_delay_days",
)


def to_model_features(req: ClaimRequestV1) -> dict:
    return {name: getattr(req, name) for name in FEATURE_ORDER}


def v2_to_model_features(req: ClaimRequestV2) -> dict:
    d = req.claimDetails
    return {
        "claim_amount": d.amount,
        "policy_tenure_days": d.policyTenureDays,
        "previous_claims": d.previousClaims,
        "incident_delay_days": d.incidentDelayDays,
    }
