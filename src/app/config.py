"""Configuración del servicio.

Todo valor proviene del entorno para que la misma imagen inmutable sirva en
cualquier namespace sin reconstruirse.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

DEFAULT_PORT = 3000

#: Versión que se informa cuando ``APP_VERSION`` no llega. Es el mismo ``0.0.0``
#: que usa el ``ARG`` del Dockerfile: un número que nadie publica. Sirve para que
#: una imagen mal construida se delate en ``/health`` en lugar de informar de una
#: versión plausible.
UNKNOWN_VERSION = "0.0.0"

#: Mismo criterio para el commit: desconocido se dice, no se inventa.
UNKNOWN_COMMIT = "unknown"


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Configuración efectiva del servicio. Inmutable a propósito."""

    service_name: str
    version: str
    commit_sha: str
    port: int
    greeting: str
    base_path: str


def _read_port(value: str | None) -> int:
    if value is None or value.strip() == "":
        return DEFAULT_PORT
    try:
        parsed = int(value, 10)
    except ValueError:
        raise ValueError(f'PORT invalido: "{value}". Debe ser un entero entre 1 y 65535.') from None
    if parsed <= 0 or parsed > 65535:
        raise ValueError(f'PORT invalido: "{value}". Debe ser un entero entre 1 y 65535.')
    return parsed


def _read_base_path(value: str | None) -> str:
    """Normaliza el prefijo bajo el que sirve la aplicacion.

    Vacio significa «sirve en la raiz», que es el comportamiento de siempre y el
    de cualquier despliegue que no se publique en publico.

    Por que existe: cuando el servicio se expone por un tunel con un solo dominio
    estatico, cada aplicacion vive bajo su propio prefijo de ruta. Y NADIE
    reescribe esa ruta por el camino —ni el Ingress que renderiza el framework ni
    el operador que lo traduce—, asi que lo que el cliente pide es lo que llega
    aqui: si el publico pide ``/py/health``, esta aplicacion tiene que servir
    ``/py/health``, no ``/health``.
    """
    if value is None or value.strip() == "":
        return ""
    text = value.strip()
    if not text.startswith("/"):
        raise ValueError(f'BASE_PATH invalido: "{text}". Tiene que empezar por "/" o estar vacio.')
    # FastAPI rechaza un prefijo de router terminado en "/", y ademas duplicaria
    # la barra al componerlo con la ruta: "/py/" + "/" daria "/py//".
    text = text.rstrip("/")
    # Un BASE_PATH de "/" es la raiz dicha de otra forma, no un prefijo.
    return text


def load_config(env: Mapping[str, str] | None = None) -> AppConfig:
    """Lee la configuración del entorno. Falla pronto ante un PORT imposible."""
    source: Mapping[str, str] = os.environ if env is None else env
    return AppConfig(
        service_name=source.get("SERVICE_NAME") or "mibanco-challenge-api-py",
        version=source.get("APP_VERSION") or UNKNOWN_VERSION,
        commit_sha=source.get("COMMIT_SHA") or UNKNOWN_COMMIT,
        port=_read_port(source.get("PORT")),
        # El reto exige este texto exacto. No es configurable a propósito: si lo
        # fuera, un despliegue mal parametrizado incumpliría el requisito sin que
        # ningún control lo notara.
        greeting="Hola Mibanco Challenge",
        base_path=_read_base_path(source.get("BASE_PATH")),
    )
