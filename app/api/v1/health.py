"""Health and readiness probe endpoints."""

import logging

from fastapi import APIRouter, Response, status
from pymongo.errors import PyMongoError

from app.core.config import get_settings
from app.core.database import db_manager
from app.schemas.common import HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Liveness check",
    description="Confirms the FastAPI process is running and able to serve HTTP requests.",
)
async def liveness() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database=None,
    )


@router.get(
    "/health/ready",
    response_model=HealthResponse,
    summary="Readiness check (MongoDB ping)",
    description="Verifies both the API service and its MongoDB database connection are healthy.",
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "MongoDB is unreachable.",
            "model": HealthResponse,
        }
    },
)
async def readiness(response: Response) -> HealthResponse:
    settings = get_settings()
    try:
        await db_manager.ping()
        db_status = "connected"
        overall = "ok"
    except (PyMongoError, RuntimeError):
        logger.warning("Readiness probe failed: MongoDB unreachable.")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        db_status = "disconnected"
        overall = "degraded"

    return HealthResponse(
        status=overall,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database=db_status,
    )
