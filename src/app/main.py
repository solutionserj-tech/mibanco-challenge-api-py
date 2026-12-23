"""Fabrica de la aplicacion."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import AppConfig, load_config
from app.logger import logger
from app.routes.health import health_router
from app.routes.root import root_router


def create_app(config: AppConfig | None = None) -> FastAPI:
    cfg = config or load_config()

    # docs_url/redoc_url/openapi_url a None: este servicio expone dos endpoints y
    # no necesita interfaz de exploracion. Dejarla puesta publica el esquema y la
    # version del framework sin que nadie la haya pedido.
    app = FastAPI(
        title=cfg.service_name,
        version=cfg.version,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    app.include_router(root_router(cfg))
    app.include_router(health_router(cfg))

    @app.exception_handler(404)
    async def not_found(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=404, content={"error": "not_found", "path": request.url.path}
        )

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception) -> JSONResponse:
        # El detalle va al log, no a la respuesta: un stack trace en el cuerpo es
        # informacion gratuita para quien este probando el servicio.
        logger.error("unhandled_error", extra={"context": {"error": str(exc)}})
        return JSONResponse(status_code=500, content={"error": "internal_error"})

    return app


app = create_app()
