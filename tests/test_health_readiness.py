import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.model import ModelService

V1 = {
    "claim_id": "CLM-1", "claim_amount": 25000, "policy_tenure_days": 365,
    "previous_claims": 2, "incident_delay_days": 5,
}


def test_operational():
    with TestClient(app) as c:
        assert c.get("/health").json() == {"status": "healthy", "service": "insurance-claims-api"}
        r = c.get("/ready")
        assert r.status_code == 200
        assert r.json()["status"] == "ready" and r.json()["model_loaded"] is True
        assert c.get("/version").json()["model_loaded"] is True
        assert c.post("/v1/predict", json=V1).status_code == 200


def test_model_unavailable_at_startup(monkeypatch):
    def broken(self, *args, **kwargs):
        raise FileNotFoundError("artifact missing (simulated)")

    monkeypatch.setattr(ModelService, "__init__", broken)
    with TestClient(app) as c:
        assert c.get("/health").status_code == 200
        r = c.get("/ready")
        assert r.status_code == 503
        assert r.json() == {"status": "not_ready", "model_loaded": False}
        assert c.post("/v1/predict", json=V1).status_code == 503
        assert c.post("/predict", json={k: v for k, v in V1.items() if k != "claim_id"}).status_code == 503
        assert c.get("/version").json()["model_loaded"] is False


def test_invalid_input_stays_422_when_model_down(monkeypatch):
    monkeypatch.setattr(ModelService, "__init__", lambda self, *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    with TestClient(app) as c:
        assert c.post("/v1/predict", json={**V1, "claim_amount": -1}).status_code == 422


def test_unexpected_inference_error_is_500_while_health_and_ready_ok(monkeypatch):
    def boom(self, values):
        raise RuntimeError("simulated inference failure")

    with TestClient(app, raise_server_exceptions=False) as c:
        monkeypatch.setattr(ModelService, "predict", boom)
        assert c.post("/v1/predict", json=V1).status_code == 500
        assert c.get("/health").status_code == 200
        assert c.get("/ready").status_code == 200
