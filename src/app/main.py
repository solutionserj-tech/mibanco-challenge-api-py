"""Fabrica de la aplicacion."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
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

    # Cabeceras de seguridad. Un middleware y no un parametro de cada ruta para
    # que cubra tambien los 404 y los 500: ZAP recorre la aplicacion y evalua lo
    # que encuentra, incluidos /robots.txt y /sitemap.xml, que aqui son 404.
    # Son exactamente las tres que el baseline pasivo de OWASP ZAP echa en falta
    # -el framework lo ejecuta en el CD y su gate bloquea desde `low`-, y
    # ninguna cuesta nada en una API que no sirve HTML:
    #   nosniff       el navegador no adivina el tipo de contenido.
    #   same-origin   otro origen no puede incrustar la respuesta.
    #   no-store      ningun intermediario guarda una respuesta que, en /health,
    #                 cambia en cada peticion.
    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Cache-Control"] = "no-store"
        return response

    # El prefijo publico, si lo hay. Las rutas se montan BAJO el, no se reescriben
    # al entrar: lo que el cliente pide es lo que llega aqui, porque ni el Ingress
    # que renderiza el framework ni el operador que lo traduce en un tunel tocan
    # la ruta. Con BASE_PATH vacio -el caso normal- el prefijo es "" y esto es
    # exactamente lo de antes.
    #
    # No se usa el `root_path` de FastAPI: ese parametro sirve para que la
    # aplicacion GENERE URLs correctas detras de un proxy que SI quita el
    # prefijo, y aqui nadie lo quita. Usarlo dejaria /py/health sin servir.
    app.include_router(root_router(cfg), prefix=cfg.base_path)
    app.include_router(health_router(cfg), prefix=cfg.base_path)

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
