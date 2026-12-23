"""Pruebas de la carga de configuracion."""

from __future__ import annotations

import pytest

from app.config import load_config


def test_puerto_por_defecto_cuando_port_no_esta_definido() -> None:
    assert load_config({}).port == 3000


def test_respeta_port_cuando_es_un_entero_valido() -> None:
    assert load_config({"PORT": "8080"}).port == 8080


def test_rechaza_un_port_no_numerico() -> None:
    with pytest.raises(ValueError, match="PORT invalido"):
        load_config({"PORT": "ochenta"})


def test_rechaza_un_port_fuera_de_rango() -> None:
    with pytest.raises(ValueError, match="PORT invalido"):
        load_config({"PORT": "70000"})


def test_expone_el_saludo_exacto_exigido_por_el_reto() -> None:
    assert load_config({}).greeting == "Hola Mibanco Challenge"


def test_no_inventa_una_version_cuando_app_version_no_esta_definida() -> None:
    # Una imagen mal construida tiene que delatarse en /health. Si la version
    # desconocida se informara como la del momento, el campo serviria para
    # confirmar cualquier cosa y no distinguiria un release de otro.
    assert load_config({}).version == "0.0.0"
    assert load_config({}).commit_sha == "unknown"


def test_propaga_metadatos_de_trazabilidad_desde_el_entorno() -> None:
    config = load_config({"APP_VERSION": "1.4.2", "COMMIT_SHA": "abc1234", "SERVICE_NAME": "svc"})
    assert (config.version, config.commit_sha, config.service_name) == (
        "1.4.2",
        "abc1234",
        "svc",
    )


def test_la_configuracion_es_inmutable() -> None:
    # frozen=True no es decoracion: si fuera mutable, un handler podria cambiar
    # la version que se informa en /health en tiempo de ejecucion.
    config = load_config({})
    with pytest.raises(AttributeError):
        config.version = "9.9.9"  # type: ignore[misc]
