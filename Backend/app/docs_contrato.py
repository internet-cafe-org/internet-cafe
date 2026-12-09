"""Publicación de la documentación interactiva directamente desde el contrato OpenAPI.

Sirve ``Backend/openapi.yaml`` en YAML y JSON y publica Swagger UI (``/docs``) y
ReDoc (``/redoc``) apuntando al contrato en lugar del esquema auto-generado,
conservando ``/openapi.json`` para la validación interna de la app.

Solo se publican en ``dev`` y ``test`` (``settings.documentacion_publica``). En
producción todas estas rutas responden 404 igual que una ruta que no existe.
"""

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from fastapi import APIRouter, Depends
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse, Response

from app.config import settings
from app.errors import AppError, ErrorCode

RUTA_CONTRATO = Path(__file__).resolve().parents[1] / "openapi.yaml"


def exigir_documentacion_publica() -> None:
    """Cierra la documentación fuera de ``dev`` y ``test``.

    Raises:
        AppError: ``NOT_FOUND``, con la misma respuesta de una ruta inexistente,
            si el entorno no publica la documentación.
    """
    if not settings.documentacion_publica:
        raise AppError(ErrorCode.NOT_FOUND)


router = APIRouter(include_in_schema=False, dependencies=[Depends(exigir_documentacion_publica)])


@lru_cache(maxsize=1)
def leer_contrato_yaml() -> str:
    """Lee el texto original de ``Backend/openapi.yaml``.

    Returns:
        Contenido UTF-8 del archivo de contrato OpenAPI.
    """
    return RUTA_CONTRATO.read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def cargar_contrato_openapi() -> dict[str, Any]:
    """Carga y parsea el contrato ``Backend/openapi.yaml`` como diccionario.

    Returns:
        Especificación OpenAPI 3.0.3 lista para serializarse como JSON.
    """
    datos = yaml.safe_load(leer_contrato_yaml())
    if not isinstance(datos, dict):
        raise ValueError("El contrato OpenAPI debe ser un objeto YAML en la raíz.")
    return datos


@router.get("/contrato/openapi.yaml")
def obtener_contrato_yaml() -> Response:
    """Devuelve el contrato OpenAPI en su formato YAML original."""
    return Response(
        content=leer_contrato_yaml(),
        media_type="application/yaml; charset=utf-8",
    )


@router.get("/contrato/openapi.json")
def obtener_contrato_json() -> JSONResponse:
    """Devuelve el contrato OpenAPI (``openapi.yaml``) serializado en JSON."""
    return JSONResponse(content=cargar_contrato_openapi())


@router.get("/docs")
def swagger_ui_contrato() -> HTMLResponse:
    """Publica Swagger UI cargando las rutas y ejemplos desde ``/contrato/openapi.json``."""
    return get_swagger_ui_html(
        openapi_url="/contrato/openapi.json",
        title=f"{settings.app_name} — Swagger UI",
    )


@router.get("/redoc")
def redoc_contrato() -> HTMLResponse:
    """Publica ReDoc cargando las rutas y ejemplos desde ``/contrato/openapi.json``."""
    return get_redoc_html(
        openapi_url="/contrato/openapi.json",
        title=f"{settings.app_name} — ReDoc",
    )
