"""Pruebas unitarias de los ejemplos del contrato y la documentación estática (BE-17)."""

from pathlib import Path

import pytest
import yaml

from tools import generar_docs_api

RAIZ_BACKEND = Path(__file__).resolve().parents[2]
RAIZ_REPO = RAIZ_BACKEND.parent
DOC = yaml.safe_load((RAIZ_BACKEND / "openapi.yaml").read_text(encoding="utf-8"))
HTML_ESTATICO = RAIZ_REPO / "docs" / "api" / "index.html"

OPERACIONES = [
    (ruta, metodo, op)
    for ruta, metodos in DOC["paths"].items()
    for metodo, op in metodos.items()
    if metodo in {"get", "post", "put", "patch", "delete"}
]


def test_contrato_declara_servidores_y_tags() -> None:
    urls = [s["url"] for s in DOC.get("servers", [])]
    assert "http://localhost:8000" in urls
    assert len(urls) >= 2

    tags_declarados = {t["name"] for t in DOC.get("tags", [])}
    tags_usados = {tag for _, _, op in OPERACIONES for tag in op.get("tags", [])}
    assert tags_usados <= tags_declarados


@pytest.mark.parametrize(("ruta", "metodo", "op"), OPERACIONES)
def test_cada_operacion_tiene_ejemplos_en_cuerpo_y_exito(ruta: str, metodo: str, op: dict) -> None:
    cuerpo = op.get("requestBody", {}).get("content", {}).get("application/json")
    if cuerpo is not None:
        assert "examples" in cuerpo or "example" in cuerpo, f"Falta ejemplo de requestBody en {metodo.upper()} {ruta}"

    for status_code, resp in op.get("responses", {}).items():
        if not status_code.startswith("2"):
            continue
        for media_type, detalle in resp.get("content", {}).items():
            assert "examples" in detalle or "example" in detalle, (
                f"Falta ejemplo de respuesta {status_code} ({media_type}) en {metodo.upper()} {ruta}"
            )


def test_respuestas_de_error_tienen_ejemplos_rfc9457() -> None:
    for nombre, resp in DOC["components"]["responses"].items():
        contenido = resp["content"]["application/problem+json"]
        assert "examples" in contenido or "example" in contenido, f"Falta ejemplo en response {nombre}"


def test_docs_estaticos_sincronizados_con_el_contrato() -> None:
    assert HTML_ESTATICO.is_file(), "Falta docs/api/index.html; ejecuta python -m tools.generar_docs_api"
    contenido = HTML_ESTATICO.read_text(encoding="utf-8")
    assert "Redoc.init" in contenido
    assert "/api/v1/auth/login" in contenido
    assert generar_docs_api.main(["--check"]) == 0
