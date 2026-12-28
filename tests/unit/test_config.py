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


def test_sin_base_path_la_aplicacion_sirve_en_la_raiz() -> None:
    # El caso normal: un despliegue que no se publica en publico no tiene
    # prefijo, y el comportamiento tiene que ser exactamente el de siempre.
    assert load_config({}).base_path == ""
    assert load_config({"BASE_PATH": ""}).base_path == ""
    assert load_config({"BASE_PATH": "   "}).base_path == ""


def test_base_path_de_una_sola_barra_es_la_raiz_dicha_de_otra_forma() -> None:
    assert load_config({"BASE_PATH": "/"}).base_path == ""


def test_normaliza_la_barra_final_del_base_path() -> None:
    # FastAPI rechaza un prefijo de router terminado en "/", y ademas lo
    # duplicaria al componerlo con la ruta: "/py/" + "/" daria "/py//".
    assert load_config({"BASE_PATH": "/py/"}).base_path == "/py"
    assert load_config({"BASE_PATH": "/py"}).base_path == "/py"


def test_rechaza_un_base_path_que_no_empieza_por_barra() -> None:
    # Un prefijo relativo no significa nada en una URL, y dejarlo pasar montaria
    # las rutas en un sitio que nadie puede pedir.
    with pytest.raises(ValueError, match="BASE_PATH invalido"):
        load_config({"BASE_PATH": "py"})
