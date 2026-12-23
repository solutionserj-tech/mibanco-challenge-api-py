"""Pruebas del formato de log."""

from __future__ import annotations

import io
import json

from app.logger import build_logger


def _emitir(nivel: str, mensaje: str, **kwargs: object) -> dict[str, object]:
    stream = io.StringIO()
    logger = build_logger("prueba", stream)
    getattr(logger, nivel)(mensaje, **kwargs)
    # json.loads devuelve Any; se anota aqui para que mypy estricto no lo deje
    # escapar hacia el resto de la prueba.
    registro: dict[str, object] = json.loads(stream.getvalue().strip())
    return registro


def test_cada_registro_es_una_linea_json_valida() -> None:
    registro = _emitir("info", "arranque")
    assert registro["level"] == "info"
    assert registro["message"] == "arranque"


def test_el_contexto_se_mezcla_en_la_raiz_del_objeto() -> None:
    registro = _emitir("error", "fallo", extra={"context": {"error": "roto"}})
    assert registro["error"] == "roto"
    assert registro["level"] == "error"


def test_el_timestamp_va_en_utc_con_sufijo_z() -> None:
    assert str(_emitir("info", "x")["timestamp"]).endswith("Z")
