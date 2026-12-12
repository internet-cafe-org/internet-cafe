"""SEC-11: el probador de seguridad contra la API local.

Corre ``tools/sec11_pruebas_dev.py`` contra la app en memoria. Comprueba dos
cosas: que las defensas de la API pasan las pruebas, y que el probador de verdad
detecta una defensa apagada (si no, un informe en verde no probaría nada).
"""

import httpx
import pytest

from app.config import settings
from app.routers import auth
from tests.integration.test_auth_registro_login import (  # noqa: F401  (fixtures)
    _registro,
    claves,
    cliente,
)
from tools import sec11_pruebas_dev as sec11


@pytest.fixture
def con_limites(monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)


async def _ejecutar(cliente) -> dict[str, sec11.Resultado]:
    await cliente.post("/api/v1/auth/register", json=_registro())
    resultados = await sec11.ejecutar(
        cliente, "", "", settings.frontend_base_url, _registro()["email"], solo_api=True
    )
    return {r.nombre: r for r in resultados}


async def test_la_api_local_pasa_las_pruebas_de_sec11(cliente, con_limites) -> None:
    resultados = await _ejecutar(cliente)
    fallas = [f"{r.nombre}: {r.detalle}" for r in resultados.values() if r.estado == "FALLA"]
    assert fallas == []
    assert resultados["Enumeración en el login"].estado in ("OK", "AVISO")
    assert resultados["Rate limit a través de Vercel con X-Forwarded-For falso"].estado == "OK"


async def test_detecta_un_origin_ajeno_aceptado(cliente, con_limites, monkeypatch) -> None:
    monkeypatch.setattr(auth, "origen_permitido", lambda _origen: True)
    resultados = await _ejecutar(cliente)
    assert resultados["CSRF con Origin ajeno en /auth/refresh"].estado == "FALLA"


async def test_detecta_el_rate_limit_apagado(cliente, monkeypatch) -> None:
    monkeypatch.setattr(settings, "rate_limit_enabled", False)
    resultados = await _ejecutar(cliente)
    assert resultados["Rate limit a través de Vercel con X-Forwarded-For falso"].estado == "FALLA"


def test_revisar_cabeceras_marca_las_que_faltan() -> None:
    respuesta = httpx.Response(200, headers={"X-Frame-Options": "DENY"})
    r = sec11.revisar_cabeceras("x", respuesta, {"X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff"})
    assert r.estado == "FALLA" and "X-Content-Type-Options" in r.detalle


def test_el_informe_resume_sin_datos_personales() -> None:
    texto = sec11.informe(
        [sec11.Resultado("A", "OK", "bien"), sec11.Resultado("B", "FALLA", "mal")], "https://w", "https://a"
    )
    assert "1 fallas" in texto and "@" not in texto
