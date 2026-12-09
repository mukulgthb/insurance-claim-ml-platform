"""API contracts (what callers send and receive). Not the model contract."""
from pydantic import BaseModel, ConfigDict, Field

CLAIM_ID_PATTERN = r"^[A-Za-z0-9_-]+$"


# ---- V1: flat schema (strict types, unknown fields forbidden) ----
class ClaimRequestV1(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    claim_id: str = Field(min_length=1, max_length=64, pattern=CLAIM_ID_PATTERN)
    claim_amount: float = Field(gt=0, le=1_000_000, allow_inf_nan=False)
    policy_tenure_days: int = Field(ge=1, le=36500)
    previous_claims: int = Field(ge=0, le=50)
    incident_delay_days: int = Field(ge=0, le=365)


class PredictionResponseV1(BaseModel):
    claim_id: str
    model_version: str
    requires_manual_review: bool
    review_probability: float = Field(ge=0, le=1)


# ---- V2: nested schema ----
class ClaimDetailsV2(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    amount: float = Field(gt=0, le=1_000_000, allow_inf_nan=False)
    policyTenureDays: int = Field(ge=1, le=36500)
    previousClaims: int = Field(ge=0, le=50)
    incidentDelayDays: int = Field(ge=0, le=365)


class ClaimRequestV2(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claimId: str = Field(
        strict=True, min_length=1, max_length=64, pattern=CLAIM_ID_PATTERN
    )
    claimDetails: ClaimDetailsV2


class PredictionResponseV2(BaseModel):
    claimId: str
    modelVersion: str
    requiresManualReview: bool
    reviewProbability: float = Field(ge=0, le=1)
