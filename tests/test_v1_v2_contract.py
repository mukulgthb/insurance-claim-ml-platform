import pytest
from fastapi.testclient import TestClient

from app.adapters import FEATURE_ORDER, to_model_features, v2_to_model_features
from app.main import app
from app.schemas import ClaimRequestV1, ClaimRequestV2

V1 = {
    "claim_id": "CLM-1001", "claim_amount": 25000, "policy_tenure_days": 365,
    "previous_claims": 2, "incident_delay_days": 5,
}
LEGACY = {k: v for k, v in V1.items() if k != "claim_id"}
V2 = {
    "claimId": "CLM-1001",
    "claimDetails": {
        "amount": 25000, "policyTenureDays": 365,
        "previousClaims": 2, "incidentDelayDays": 5,
    },
}
FEATURES = ["claim_amount", "policy_tenure_days", "previous_claims", "incident_delay_days"]


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


# ---------- V1 ----------
def test_v1_valid(client):
    r = client.post("/v1/predict", json=V1)
    assert r.status_code == 200
    body = r.json()
    assert body["claim_id"] == "CLM-1001"
    assert set(body) == {"claim_id", "model_version", "requires_manual_review", "review_probability"}


@pytest.mark.parametrize("field", FEATURES + ["claim_id"])
def test_v1_missing_field(client, field):
    payload = {k: v for k, v in V1.items() if k != field}
    assert client.post("/v1/predict", json=payload).status_code == 422


@pytest.mark.parametrize("changes", [
    {"claim_amount": -1}, {"claim_amount": 0}, {"policy_tenure_days": 0},
    {"policy_tenure_days": -5}, {"previous_claims": -1}, {"incident_delay_days": -1},
    {"claim_id": ""}, {"claim_id": "has space"}, {"claim_id": "x" * 65},
    {"claim_id": 123}, {"previous_claims": "2"}, {"claim_amount": "25000"},
    {"unexpected": 1},
], ids=lambda c: "-".join(c))
def test_v1_invalid_values(client, changes):
    assert client.post("/v1/predict", json={**V1, **changes}).status_code == 422


def test_v1_malformed_json(client):
    r = client.post("/v1/predict", content="{not json",
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 422


def test_v1_wrong_path_and_method(client):
    assert client.post("/v1/nothing", json=V1).status_code == 404
    assert client.get("/v1/predict").status_code == 405


def test_adapter_order_and_claim_id_excluded():
    features = to_model_features(ClaimRequestV1(**V1))
    assert list(features) == list(FEATURE_ORDER)
    assert "claim_id" not in features


def test_claim_id_does_not_change_prediction(client):
    a = client.post("/v1/predict", json=V1).json()
    b = client.post("/v1/predict", json={**V1, "claim_id": "OTHER-2"}).json()
    assert a["review_probability"] == b["review_probability"]
    assert b["claim_id"] == "OTHER-2"


def test_json_key_order_irrelevant(client):
    reordered = dict(reversed(list(V1.items())))
    assert client.post("/v1/predict", json=V1).json() == client.post("/v1/predict", json=reordered).json()


# ---------- legacy compatibility ----------
def test_legacy_still_works_and_matches_v1(client):
    legacy = client.post("/predict", json=LEGACY)
    assert legacy.status_code == 200
    assert "claim_id" not in legacy.json()
    v1 = client.post("/v1/predict", json=V1).json()
    assert legacy.json()["review_probability"] == v1["review_probability"]


def test_legacy_rejects_claim_id(client):
    assert client.post("/predict", json=V1).status_code == 422


# ---------- V2 ----------
def test_v2_valid_and_equivalent_to_v1(client):
    r = client.post("/v2/predict", json=V2)
    assert r.status_code == 200
    body = r.json()
    assert body["claimId"] == "CLM-1001"
    v1 = client.post("/v1/predict", json=V1).json()
    assert body["reviewProbability"] == v1["review_probability"]
    assert body["requiresManualReview"] == v1["requires_manual_review"]
    assert body["modelVersion"] == v1["model_version"]


def test_v2_adapter_matches_v1_adapter():
    assert v2_to_model_features(ClaimRequestV2(**V2)) == to_model_features(ClaimRequestV1(**V1))


@pytest.mark.parametrize("payload", [
    {"claimId": "A"},
    {"claimDetails": V2["claimDetails"]},
    {**V2, "claimDetails": {**V2["claimDetails"], "amount": -1}},
    {**V2, "claimDetails": {**V2["claimDetails"], "policyTenureDays": 0}},
    {**V2, "claimDetails": {k: v for k, v in V2["claimDetails"].items() if k != "amount"}},
    {**V2, "claimDetails": {**V2["claimDetails"], "previousClaims": "2"}},
    {**V2, "extra": 1},
    {**V2, "claimId": ""},
    {**V2, "claimId": 5},
], ids=["no-details", "no-id", "neg-amount", "zero-tenure", "missing-amount",
        "string-int", "extra-top", "empty-id", "int-id"])
def test_v2_invalid(client, payload):
    assert client.post("/v2/predict", json=payload).status_code == 422


def test_v2_flat_payload_rejected(client):
    assert client.post("/v2/predict", json=V1).status_code == 422


def test_swagger_lists_all_versions(client):
    paths = client.get("/openapi.json").json()["paths"]
    for p in ("/predict", "/v1/predict", "/v2/predict", "/health", "/ready", "/version"):
        assert p in paths
