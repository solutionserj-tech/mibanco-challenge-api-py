"""Pruebas sobre la aplicacion HTTP real, no sobre funciones sueltas."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import load_config
from app.main import create_app

CLIENT = TestClient(create_app(load_config({"APP_VERSION": "1.0.0", "COMMIT_SHA": "integration"})))


def test_get_health_devuelve_200_y_el_payload_completo() -> None:
    response = CLIENT.get("/health")
    assert response.status_code == 200
    cuerpo = response.json()
    assert cuerpo["status"] == "ok"
    assert cuerpo["version"] == "1.0.0"
    assert cuerpo["commit"] == "integration"
    assert set(cuerpo) == {
        "status",
        "service",
        "version",
        "commit",
        "uptimeSeconds",
        "timestamp",
    }


def test_get_raiz_devuelve_el_texto_exacto_en_text_plain() -> None:
    response = CLIENT.get("/")
    assert response.status_code == 200
    # El requisito es el texto exacto, no un 200 con cualquier cuerpo.
    assert response.text == "Hola Mibanco Challenge"
    assert response.headers["content-type"].startswith("text/plain")


def test_una_ruta_inexistente_devuelve_404_con_cuerpo_json() -> None:
    response = CLIENT.get("/no-existe")
    assert response.status_code == 404
    assert response.json() == {"error": "not_found", "path": "/no-existe"}


def test_las_tres_cabeceras_de_seguridad_que_el_gate_de_dast_exige() -> None:
    response = CLIENT.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert response.headers["cache-control"] == "no-store"


def test_esas_cabeceras_estan_tambien_en_una_respuesta_de_error() -> None:
    # ZAP recorre la aplicacion y evalua lo que encuentra, incluidos los 404 de
    # /robots.txt y /sitemap.xml. Si las cabeceras solo cubrieran las rutas
    # felices, el escaneo seguiria bloqueando el release.
    response = CLIENT.get("/no-existe")
    assert response.status_code == 404
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert response.headers["cache-control"] == "no-store"


def test_no_se_publica_el_esquema_openapi() -> None:
    # docs_url y openapi_url estan desactivados a proposito: este servicio no
    # necesita interfaz de exploracion y publicarla regala informacion.
    assert CLIENT.get("/openapi.json").status_code == 404
    assert CLIENT.get("/docs").status_code == 404


# --- La aplicacion sirve BAJO su prefijo publico ----------------------------
#
# Cuando el servicio se expone por un tunel con un solo dominio estatico, cada
# aplicacion vive bajo su propio prefijo. Nadie reescribe la ruta por el camino:
# ni el Ingress que renderiza el framework, ni el operador que lo traduce. Asi
# que lo que el cliente pide es lo que llega aqui.

CLIENT_CON_PREFIJO = TestClient(
    create_app(
        load_config({"APP_VERSION": "1.0.0", "COMMIT_SHA": "integration", "BASE_PATH": "/py"})
    )
)


def test_con_prefijo_las_dos_rutas_responden_bajo_el() -> None:
    assert CLIENT_CON_PREFIJO.get("/py/health").status_code == 200
    raiz = CLIENT_CON_PREFIJO.get("/py/")
    assert raiz.status_code == 200
    assert raiz.text == "Hola Mibanco Challenge"


def test_con_prefijo_la_ruta_sin_prefijar_deja_de_existir() -> None:
    # Esto es lo que hace que el prefijo sea real y no decorativo. Si /health
    # siguiera respondiendo, la sonda de Kubernetes acertaria apuntando al sitio
    # equivocado y el 404 del publico no lo veria nadie.
    assert CLIENT_CON_PREFIJO.get("/health").status_code == 404
    assert CLIENT_CON_PREFIJO.get("/").status_code == 404


def test_el_prefijo_sin_barra_final_redirige_a_la_forma_canonica() -> None:
    # La ruta del Ingress es `/py` y la aplicacion sirve `/py/`. Starlette
    # resuelve la diferencia con un 307, que es comportamiento estandar y no hay
    # que apagarlo: el smoke test del framework pide `/py/` directamente y el
    # publico que escriba `/py` llega igual.
    sin_barra = CLIENT_CON_PREFIJO.get("/py", follow_redirects=False)
    assert sin_barra.status_code == 307
    assert CLIENT_CON_PREFIJO.get("/py").status_code == 200


def test_el_404_con_prefijo_sigue_informando_la_ruta_pedida() -> None:
    response = CLIENT_CON_PREFIJO.get("/py/no-existe")
    assert response.status_code == 404
    assert response.json() == {"error": "not_found", "path": "/py/no-existe"}


def test_las_cabeceras_de_seguridad_cubren_tambien_las_rutas_prefijadas() -> None:
    response = CLIENT_CON_PREFIJO.get("/py/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert response.headers["cache-control"] == "no-store"
