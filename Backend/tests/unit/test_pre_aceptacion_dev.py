"""QA-15: las comprobaciones automáticas de la pre-aceptación en dev.

Se prueban contra una API y una web simuladas con ``httpx.MockTransport``: un dev sano
pasa todo, y cada defecto conocido se detecta sin crear cuentas.
"""

import json

import httpx
import pytest

from tools import pre_aceptacion_dev as pre

API = "https://api.prueba.invalid"
WEB = "https://web.prueba.invalid"


def _error_422(*campos: str) -> httpx.Response:
    errores = [{"field": c, "message": "inválido"} for c in campos]
    return httpx.Response(422, json={"status": 422, "code": "VALIDATION_ERROR", "errors": errores})


def _validar_registro(cuerpo: dict, validar_dominio: bool) -> httpx.Response:
    campos = []
    if validar_dominio and cuerpo["email"].endswith(".invalid"):
        campos.append("body.email")
    if not 10 <= len(cuerpo["password"]) <= 128:
        campos.append("body.password")
    if cuerpo["privacy_consent"] is not True:
        campos.append("body.privacy_consent")
    return _error_422(*campos) if campos else httpx.Response(202)


def _servidor(
    *,
    rutas: tuple[str, ...] = pre.RUTAS_ESPERADAS,
    validar_dominio: bool = True,
    base: str = "connected",
    registros: list | None = None,
):
    def manejar(peticion: httpx.Request) -> httpx.Response:
        url = str(peticion.url)
        ruta = peticion.url.path
        if url.startswith(WEB):
            return httpx.Response(200, headers={"content-type": "text/html; charset=utf-8"}, text="<html>")
        if ruta == "/healthz":
            return httpx.Response(200, json={"status": "ok"})
        if ruta == "/readyz":
            return httpx.Response(200 if base == "connected" else 503, json={"database": base})
        if ruta == "/openapi.json":
            return httpx.Response(200, json={"info": {"version": "9.9.9"}, "paths": dict.fromkeys(rutas, {})})
        if ruta == "/api/v1/auth/register":
            datos = json.loads(peticion.content)
            respuesta = _validar_registro(datos, validar_dominio)
            if registros is not None and respuesta.status_code == 202:
                registros.append(datos["email"])
            return respuesta
        if ruta == "/api/v1/auth/refresh":
            ajeno = peticion.headers.get("origin") == pre.ORIGEN_AJENO
            return httpx.Response(403 if ajeno else 401)
        return httpx.Response(401)

    return httpx.Client(transport=httpx.MockTransport(manejar))


def _por_id(resultados: list[pre.Resultado]) -> dict[str, pre.Resultado]:
    return {r.id: r for r in resultados}


def test_dev_sano_pasa_todo():
    with _servidor() as cliente:
        resultados = pre.ejecutar(cliente, API, WEB)
    assert [r.id for r in resultados] == [c.id for c in pre.COMPROBACIONES]
    assert all(r.pasa for r in resultados), [r for r in resultados if not r.pasa]


def test_detecta_despliegue_sin_rutas_de_develop():
    viejas = tuple(r for r in pre.RUTAS_ESPERADAS if "/admin/users" not in r)
    with _servidor(rutas=viejas) as cliente:
        resultado = _por_id(pre.ejecutar(cliente, API, WEB))["API-03"]
    assert not resultado.pasa
    assert "/api/v1/admin/users" in resultado.detalle


def test_detecta_dominio_sin_validar_sin_crear_la_cuenta():
    registros: list = []
    with _servidor(validar_dominio=False, registros=registros) as cliente:
        resultados = _por_id(pre.ejecutar(cliente, API, WEB))
    assert not resultados["E01-2"].pasa
    assert resultados["E01-3"].pasa
    assert resultados["E01-4"].pasa
    # Cada registro lleva otro dato inválido: aunque el dominio pase, nada se crea.
    assert registros == []


def test_base_caida_falla_readyz():
    with _servidor(base="disconnected") as cliente:
        resultado = _por_id(pre.ejecutar(cliente, API, WEB))["API-02"]
    assert not resultado.pasa


def test_error_de_red_cuenta_como_falla():
    def caido(peticion: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sin red", request=peticion)

    with httpx.Client(transport=httpx.MockTransport(caido)) as cliente:
        resultados = pre.ejecutar(cliente, API, WEB)
    assert not any(r.pasa for r in resultados)
    assert all(r.detalle == "error: ConnectError" for r in resultados)


@pytest.mark.parametrize("pasa, texto", [(True, "pasa"), (False, "falla")])
def test_fila_markdown(pasa, texto):
    resultado = pre.Resultado("API-01", "Entorno", "Salud", pasa, "HTTP 200")
    assert pre.fila(resultado) == f"| API-01 | Entorno | Salud | {texto} | HTTP 200 |"


def test_main_devuelve_1_si_algo_falla(monkeypatch, capsys):
    monkeypatch.setattr(pre, "ejecutar", lambda *_: [pre.Resultado("X", "c", "d", False, "x")])
    assert pre.main(["--api", API, "--web", WEB]) == 1
    assert "| X | c | d | falla | x |" in capsys.readouterr().out
