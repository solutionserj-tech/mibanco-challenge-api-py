"""Punto de entrada del contenedor.

Uvicorn se arranca desde codigo y no desde la linea de comandos para que el
puerto salga de la configuracion -una sola fuente- y para que el proceso de
Python sea PID 1 y reciba SIGTERM directamente: sin eso, un rollout corta las
conexiones en vuelo en lugar de esperar a que terminen.
"""

from __future__ import annotations

import uvicorn

from app.config import load_config
from app.logger import logger
from app.main import create_app


def main() -> None:
    config = load_config()
    logger.info(
        "server_starting",
        extra={
            "context": {
                "service": config.service_name,
                "version": config.version,
                "commit": config.commit_sha,
                "port": config.port,
            }
        },
    )
    uvicorn.run(
        create_app(config),
        host="0.0.0.0",  # noqa: S104 - en un contenedor hay que escuchar en todas
        port=config.port,
        log_config=None,
        access_log=False,
        timeout_graceful_shutdown=10,
    )


if __name__ == "__main__":
    main()
