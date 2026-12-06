"""Pruebas de integración de la documentación publicada desde el contrato (BE-17)."""

import os
import secrets
import subprocess
import sys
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


def test_documentacion_cerrada_en_prod_responde_como_ruta_inexistente(monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "prod")
    cliente = TestClient(app)
    inexistente = cliente.get("/ruta-que-no-existe")

    for ruta in ("/docs", "/redoc", "/contrato/openapi.json", "/contrato/openapi.yaml"):
        respuesta = cliente.get(ruta)
        assert respuesta.status_code == 404, ruta
        cuerpo = respuesta.json()
        esperado = inexistente.json()
        assert {k: v for k, v in cuerpo.items() if k != "instance"} == {
            k: v for k, v in esperado.items() if k != "instance"
        }, ruta
        assert "swagger" not in respuesta.text.lower() and "<html" not in respuesta.text.lower()


def test_openapi_json_de_fastapi_no_se_publica_en_prod() -> None:
    """Importa la app en un proceso aparte con ``APP_ENV=prod``."""
    codigo = "from app.main import app; print(app.openapi_url)"
    for entorno, esperado in (("prod", "None"), ("staging", "None"), ("dev", "/openapi.json")):
        resultado = subprocess.run(
            [sys.executable, "-c", codigo],
            cwd=RAIZ_BACKEND,
            env={**os.environ, "APP_ENV": entorno},
            capture_output=True,
            text=True,
            check=True,
        )
        assert resultado.stdout.strip().splitlines()[-1] == esperado, entorno
