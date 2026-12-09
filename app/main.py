import logging
import os
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.adapters import to_model_features, v2_to_model_features
from app.model import ModelService
from app.schemas import (
    ClaimRequestV1,
    ClaimRequestV2,
    PredictionResponseV1,
    PredictionResponseV2,
)

APP_ENV = os.getenv("APP_ENV", "unset")
SERVICE_NAME = "insurance-claims-api"

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper())
logger = logging.getLogger("claims-api")


# ---- Legacy contract (unchanged, for existing consumers) ----
class ClaimRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    claim_amount: float = Field(
        gt=0, le=1_000_000, allow_inf_nan=False,
        description="Synthetic claim amount in INR",
    )
    policy_tenure_days: int = Field(ge=1, le=36500)
    previous_claims: int = Field(ge=0, le=50)
    incident_delay_days: int = Field(ge=0, le=365)


class PredictionResponse(BaseModel):
    model_version: str
    requires_manual_review: bool
    review_probability: float = Field(ge=0, le=1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Loading model artifact")
    logger.info("Starting API in environment=%s", APP_ENV)

    app.state.model_service = None
    app.state.model_error = None
    try:
        app.state.model_service = ModelService()
        logger.info(
            "Model loaded successfully: version=%s",
            app.state.model_service.version,
        )
    except Exception as exc:  # keep the API up; readiness reports the state
        app.state.model_error = str(exc)
        logger.error("Model unavailable: %s", exc)

    yield

    logger.info("Shutting down model service")
    app.state.model_service = None


app = FastAPI(
    title="Synthetic Insurance Claims API",
    description="Educational model-serving service using synthetic data only.",
    version="0.2.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def record_latency(request: Request, call_next):
    started = perf_counter()
    response = await call_next(request)
    duration_ms = (perf_counter() - started) * 1000
    response.headers["X-Process-Time-Ms"] = f"{duration_ms:.3f}"
    logger.info(
        "method=%s path=%s status=%s duration_ms=%.3f",
        request.method, request.url.path, response.status_code, duration_ms,
    )
    return response


def get_service(request: Request) -> ModelService:
    service = request.app.state.model_service
    if service is None:
        raise HTTPException(status_code=503, detail="Model unavailable")
    return service


@app.get("/health")
def health():
    """Liveness: the process answers. Deliberately does not touch the model."""
    return {"status": "healthy", "service": SERVICE_NAME}


@app.get("/ready")
def ready(request: Request):
    """Readiness: the model is loaded and usable."""
    service = request.app.state.model_service
    if service is None:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "model_loaded": False},
        )
    return {"status": "ready", "model_loaded": True, "model_version": service.version}


@app.get("/version")
def version(request: Request):
    service = request.app.state.model_service
    return {
        "service": SERVICE_NAME,
        "app_version": app.version,
        "model_loaded": service is not None,
        "model_version": service.version if service else None,
    }


@app.post("/predict", response_model=PredictionResponse)
def predict(payload: ClaimRequest, request: Request):
    return get_service(request).predict(payload.model_dump())


@app.post("/v1/predict", response_model=PredictionResponseV1)
def predict_v1(payload: ClaimRequestV1, request: Request):
    result = get_service(request).predict(to_model_features(payload))
    return {"claim_id": payload.claim_id, **result}


@app.post("/v2/predict", response_model=PredictionResponseV2)
def predict_v2(payload: ClaimRequestV2, request: Request):
    result = get_service(request).predict(v2_to_model_features(payload))
    return {
        "claimId": payload.claimId,
        "modelVersion": result["model_version"],
        "requiresManualReview": result["requires_manual_review"],
        "reviewProbability": result["review_probability"],
    }
