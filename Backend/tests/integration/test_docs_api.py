"""Pruebas de integración de la documentación publicada desde el contrato (BE-17)."""

import secrets
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

RAIZ_BACKEND = Path(__file__).resolve().parents[2]


def test_contrato_yaml_y_json_publicados_coinciden_con_el_archivo() -> None:
    contrato_disco = yaml.safe_load((RAIZ_BACKEND / "openapi.yaml").read_text(encoding="utf-8"))
    cliente = TestClient(app)

    r_yaml = cliente.get("/contrato/openapi.yaml")
    assert r_yaml.status_code == 200
    assert "yaml" in r_yaml.headers["content-type"]
    assert yaml.safe_load(r_yaml.text) == contrato_disco

    r_json = cliente.get("/contrato/openapi.json")
    assert r_json.status_code == 200
    assert r_json.json() == contrato_disco
    assert r_json.json()["paths"]["/api/v1/auth/login"]["post"]["responses"]["200"]["content"][
        "application/json"
    ]["examples"]


def test_docs_y_redoc_publican_desde_el_contrato() -> None:
    cliente = TestClient(app)

    r_docs = cliente.get("/docs")
    assert r_docs.status_code == 200
    assert "text/html" in r_docs.headers["content-type"]
    assert "/contrato/openapi.json" in r_docs.text
    assert r_docs.headers["x-content-type-options"] == "nosniff"
    assert r_docs.headers["x-frame-options"] == "DENY"

    r_redoc = cliente.get("/redoc")
    assert r_redoc.status_code == 200
    assert "text/html" in r_redoc.headers["content-type"]
    assert "/contrato/openapi.json" in r_redoc.text
    assert r_redoc.headers["x-content-type-options"] == "nosniff"
    assert r_redoc.headers["x-frame-options"] == "DENY"


def test_documentacion_no_expone_secretos_de_configuracion(monkeypatch) -> None:
    secreto = secrets.token_urlsafe(16)
    monkeypatch.setattr(settings, "secret_key", secreto)
    cliente = TestClient(app)

    for ruta in ("/docs", "/redoc", "/contrato/openapi.json", "/contrato/openapi.yaml"):
        respuesta = cliente.get(ruta)
        assert respuesta.status_code == 200
        assert secreto not in respuesta.text
