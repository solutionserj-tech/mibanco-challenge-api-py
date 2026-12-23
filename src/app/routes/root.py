"""Endpoint raiz.

El reto exige que GET / devuelva exactamente el texto "Hola Mibanco Challenge".
Se devuelve como text/plain para que el smoke test pueda compararlo literalmente:
un JSON con el texto dentro cumpliria la letra y no el requisito.
"""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from app.config import AppConfig


def root_router(config: AppConfig) -> APIRouter:
    router = APIRouter()

    @router.get("/", response_class=PlainTextResponse)
    def root() -> PlainTextResponse:
        return PlainTextResponse(
            content=config.greeting,
            status_code=200,
            media_type="text/plain; charset=utf-8",
        )

    return router
