"""Pruebas del cuerpo de /health, sin levantar HTTP."""

from __future__ import annotations

from datetime import UTC, datetime

from app.config import load_config
from app.routes.health import build_health_payload

CONFIG = load_config({"APP_VERSION": "2.0.0", "COMMIT_SHA": "deadbeef"})


def test_informa_estado_servicio_version_y_commit() -> None:
    payload = build_health_payload(CONFIG, 12.9)
    assert payload["status"] == "ok"
    assert payload["service"] == "mibanco-challenge-api-py"
    assert payload["version"] == "2.0.0"
    assert payload["commit"] == "deadbeef"


def test_el_uptime_se_trunca_a_segundos_enteros() -> None:
    assert build_health_payload(CONFIG, 12.9)["uptimeSeconds"] == 12


def test_el_timestamp_es_iso_8601_en_utc() -> None:
    moment = datetime(2026, 12, 23, 10, 30, 0, tzinfo=UTC)
    assert build_health_payload(CONFIG, 1, moment)["timestamp"] == "2026-12-23T10:30:00Z"
