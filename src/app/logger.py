"""Log estructurado en JSON a stdout.

Por que en JSON y no texto: lo que lee estos logs es el agente de Kubernetes, no
una persona. Un formato que hay que parsear con expresiones regulares convierte
cualquier consulta en una adivinanza.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any


class JsonFormatter(logging.Formatter):
    """Formatea cada registro como una linea JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "level": record.levelname.lower(),
            "message": record.getMessage(),
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        }
        extra = getattr(record, "context", None)
        if isinstance(extra, dict):
            payload.update(extra)
        if record.exc_info:
            payload["error"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def build_logger(name: str = "mibanco", stream: Any = None) -> logging.Logger:
    """Devuelve un logger con un unico handler JSON.

    Se construye en vez de configurarse globalmente para poder pasarle un stream
    en las pruebas y leer lo que escribe, sin tocar la configuracion del proceso.
    """
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.handlers.clear()
    handler = logging.StreamHandler(stream if stream is not None else sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    return logger


logger = build_logger()
