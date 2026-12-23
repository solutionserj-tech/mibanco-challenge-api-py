"""Endpoint de salud."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import TypedDict

from fastapi import APIRouter

from app.config import AppConfig

#: Momento en que arranco el proceso. Se fija al importar el modulo, que es lo
#: mas cerca del arranque a lo que se puede llegar sin depender del servidor.
_STARTED_AT = time.monotonic()


class HealthPayload(TypedDict):
    status: str
    service: str
    version: str
    commit: str
    uptimeSeconds: int
    timestamp: str


def build_health_payload(
    config: AppConfig,
    uptime_seconds: float,
    now: datetime | None = None,
) -> HealthPayload:
    """Construye el cuerpo de /health.

    Se expone aparte del router para poder verificarlo con una prueba unitaria
    sin levantar HTTP.
    """
    moment = now or datetime.now(UTC)
    return {
        "status": "ok",
        "service": config.service_name,
        "version": config.version,
        "commit": config.commit_sha,
        "uptimeSeconds": int(uptime_seconds),
        "timestamp": moment.isoformat().replace("+00:00", "Z"),
    }


def health_router(config: AppConfig) -> APIRouter:
    router = APIRouter()

    @router.get("/health")
    def health() -> HealthPayload:
        return build_health_payload(config, time.monotonic() - _STARTED_AT)

    return router
