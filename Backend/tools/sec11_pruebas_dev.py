"""SEC-11: pruebas de seguridad automáticas contra el entorno dev (HU-29).

Ataca el despliegue desde fuera, como lo haría cualquiera en internet, y escribe
un informe en Markdown. No modifica datos: solo intenta lo que debería fallar.

Cubre la parte automatizable de SEC-11:

- Cabeceras de seguridad de la web (Vercel) y de la API (Render).
- HTTPS obligatorio.
- CSRF: ``Origin`` ajeno en ``/auth/refresh`` y ``/auth/logout`` (SEC-03b).
- CORS: un origen ajeno no recibe permiso.
- Enumeración: login y recuperación responden igual si el correo existe o no.
- Credencial retirada: ``X-Machine-Key`` ya no autentica a un equipo (SEC-14).
- Rate limit a través de Vercel, también falsificando ``X-Forwarded-For`` (SEC-09).

El MITM con el ``.msi`` y la revisión de logs son manuales:
``docs/qa/SEC-11-pruebas-seguridad-dev.md``.

Uso (desde ``Backend/``)::

    python -m tools.sec11_pruebas_dev --correo-existente tu.correo@unipamplona.edu.co

La prueba de rate limit deja bloqueada tu IP en el login durante un minuto.
"""

import argparse
import asyncio
import re
import secrets
import statistics
import sys
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

WEB_DEV = "https://internet-cafe-dev.vercel.app"
API_DEV = "https://internet-cafe-tq03.onrender.com"
ORIGEN_AJENO = "https://atacante.example"
RUTA_AUTH = "/api/v1/auth"

# Diferencia máxima entre las medianas de tiempo de un correo existente y uno
# inexistente antes de avisar de una posible enumeración por tiempo.
UMBRAL_TIEMPO_S = 0.25


@dataclass
class Resultado:
    """Resultado de una comprobación."""

    nombre: str
    estado: str  # "OK", "FALLA" o "AVISO"
    detalle: str


def _ok(nombre: str, detalle: str) -> Resultado:
    return Resultado(nombre, "OK", detalle)


def _falla(nombre: str, detalle: str) -> Resultado:
    return Resultado(nombre, "FALLA", detalle)


def _aviso(nombre: str, detalle: str) -> Resultado:
    return Resultado(nombre, "AVISO", detalle)


def _codigo(respuesta: httpx.Response) -> str | None:
    """Devuelve el ``code`` de un error de la API, si lo hay."""
    try:
        return respuesta.json().get("code")
    except ValueError:
        return None


def _correo_inexistente() -> str:
    return f"sec11.{secrets.token_hex(6)}@test.invalid"


# ------------------------------------------------------------------ cabeceras y TLS
def revisar_cabeceras(nombre: str, respuesta: httpx.Response, esperadas: dict[str, str]) -> Resultado:
    """Comprueba que cada cabecera esté y contenga el texto esperado.

    Args:
        nombre: Nombre de la comprobación.
        respuesta: Respuesta a revisar.
        esperadas: Cabecera → texto que debe contener (vacío = solo que exista).

    Returns:
        OK si todas están; FALLA con la lista de las que faltan.
    """
    faltan = [
        cabecera
        for cabecera, texto in esperadas.items()
        if texto.lower() not in respuesta.headers.get(cabecera, "\0").lower()
    ]
    if faltan:
        return _falla(nombre, "faltan o no coinciden: " + ", ".join(faltan))
    return _ok(nombre, "presentes: " + ", ".join(esperadas))


async def cabeceras_web(cli: httpx.AsyncClient, web: str) -> Resultado:
    """Cabeceras de seguridad de la web servida por Vercel."""
    r = await cli.get(f"{web}/")
    return revisar_cabeceras(
        "Cabeceras de la web",
        r,
        {
            "Content-Security-Policy": "frame-ancestors 'none'",
            "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
            "Strict-Transport-Security": "max-age",
        },
    )


async def cabeceras_api(cli: httpx.AsyncClient, api: str) -> Resultado:
    """Cabeceras de seguridad de la API en Render."""
    r = await cli.get(f"{api}/healthz")
    return revisar_cabeceras(
        "Cabeceras de la API",
        r,
        {
            "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
            "Strict-Transport-Security": "max-age",
        },
    )


async def https_obligatorio(cli: httpx.AsyncClient, web: str) -> Resultado:
    """La web por http redirige a https."""
    nombre = "HTTPS obligatorio"
    if not web.startswith("https://"):
        return _aviso(nombre, "la URL de la web no es https; no se prueba")
    r = await cli.get("http://" + web.removeprefix("https://") + "/", follow_redirects=False)
    destino = r.headers.get("location", "")
    if r.status_code in (301, 302, 307, 308) and destino.startswith("https://"):
        return _ok(nombre, f"http responde {r.status_code} hacia https")
    return _falla(nombre, f"http responde {r.status_code} sin redirigir a https")


# ------------------------------------------------------------------------ CSRF / CORS
async def csrf_origen(cli: httpx.AsyncClient, web: str, origen_legitimo: str, ruta: str) -> Resultado:
    """Un ``Origin`` ajeno recibe 403 y el legítimo no (SEC-03b).

    Args:
        cli: Cliente HTTP.
        web: Base de la web (las peticiones van por el proxy de Vercel).
        origen_legitimo: Origen de la web, que sí debe aceptarse.
        ruta: ``refresh`` o ``logout``.

    Returns:
        El resultado de la comprobación.
    """
    nombre = f"CSRF con Origin ajeno en /auth/{ruta}"
    ajeno = await cli.post(f"{web}{RUTA_AUTH}/{ruta}", headers={"Origin": ORIGEN_AJENO})
    propio = await cli.post(f"{web}{RUTA_AUTH}/{ruta}", headers={"Origin": origen_legitimo})
    if ajeno.status_code != 403 or _codigo(ajeno) != "FORBIDDEN":
        return _falla(nombre, f"el origen ajeno recibió {ajeno.status_code} ({_codigo(ajeno)})")
    if propio.status_code == 403:
        return _falla(nombre, "el origen legítimo también recibe 403")
    return _ok(nombre, f"ajeno → 403 FORBIDDEN; legítimo → {propio.status_code}")


async def cors_ajeno(cli: httpx.AsyncClient, web: str) -> Resultado:
    """Un origen ajeno no recibe permiso de CORS."""
    nombre = "CORS con origen ajeno"
    r = await cli.options(
        f"{web}{RUTA_AUTH}/login",
        headers={"Origin": ORIGEN_AJENO, "Access-Control-Request-Method": "POST"},
    )
    permitido = r.headers.get("access-control-allow-origin", "")
    if permitido in (ORIGEN_AJENO, "*"):
        return _falla(nombre, f"la API permite el origen ajeno ({permitido})")
    return _ok(nombre, "el origen ajeno no recibe Access-Control-Allow-Origin")


# ----------------------------------------------------------------------- enumeración
async def _login(cli: httpx.AsyncClient, web: str, correo: str, **kwargs) -> tuple[httpx.Response, float]:
    inicio = time.perf_counter()
    r = await cli.post(
        f"{web}{RUTA_AUTH}/login",
        json={"email": correo, "password": "Sec11-" + secrets.token_hex(8)},
        **kwargs,
    )
    return r, time.perf_counter() - inicio


async def enumeracion_login(
    cli: httpx.AsyncClient, web: str, correo_existente: str | None, muestras: int = 3
) -> Resultado:
    """El login con un correo existente y uno inexistente responde igual.

    Usa 3 muestras por correo: el bloqueo llega con 5 fallos seguidos (RF-AUT-06),
    así que la cuenta de prueba no se bloquea.

    Args:
        cli: Cliente HTTP.
        web: Base de la web.
        correo_existente: Correo de una cuenta real del entorno, o ``None``.
        muestras: Intentos por correo.

    Returns:
        FALLA si el estado o el código difieren; AVISO si solo difiere el tiempo.
    """
    nombre = "Enumeración en el login"
    if not correo_existente:
        return _aviso(nombre, "sin --correo-existente no se puede comparar")
    existentes = [await _login(cli, web, correo_existente) for _ in range(muestras)]
    inexistentes = [await _login(cli, web, _correo_inexistente()) for _ in range(muestras)]
    firmas = {(r.status_code, _codigo(r)) for r, _ in existentes + inexistentes}
    if len(firmas) > 1:
        return _falla(nombre, f"las respuestas difieren: {sorted(firmas, key=str)}")
    dif = abs(statistics.median(t for _, t in existentes) - statistics.median(t for _, t in inexistentes))
    if dif > UMBRAL_TIEMPO_S:
        return _aviso(nombre, f"misma respuesta, pero el tiempo difiere {dif * 1000:.0f} ms")
    return _ok(nombre, f"misma respuesta {firmas.pop()}; diferencia de tiempo {dif * 1000:.0f} ms")


async def enumeracion_recuperacion(cli: httpx.AsyncClient, web: str, correo_existente: str | None) -> Resultado:
    """La recuperación responde igual si el correo existe o no."""
    nombre = "Enumeración en la recuperación de contraseña"
    if not correo_existente:
        return _aviso(nombre, "sin --correo-existente no se puede comparar")
    respuestas = [
        await cli.post(f"{web}{RUTA_AUTH}/password/forgot", json={"email": correo})
        for correo in (correo_existente, _correo_inexistente())
    ]
    firmas = {(r.status_code, r.content) for r in respuestas}
    if len(firmas) > 1:
        return _falla(nombre, f"las respuestas difieren: {[r.status_code for r in respuestas]}")
    return _ok(nombre, f"ambos correos reciben {respuestas[0].status_code} sin cuerpo")


# ------------------------------------------------------------------ credencial retirada
async def credencial_retirada(cli: httpx.AsyncClient, api: str) -> Resultado:
    """``X-Machine-Key`` ya no autentica a un equipo (SEC-14)."""
    nombre = "Credencial provisional retirada (SEC-14)"
    r = await cli.post(
        f"{api}/api/v1/machine/heartbeat",
        headers={"X-Machine-Code": "PC-01", "X-Machine-Key": secrets.token_urlsafe(32)},
    )
    if r.status_code == 401 and _codigo(r) == "MACHINE_SIGNATURE_INVALID":
        return _ok(nombre, "X-Machine-Key no autentica: 401 MACHINE_SIGNATURE_INVALID")
    return _falla(nombre, f"respuesta inesperada {r.status_code} ({_codigo(r)})")


# -------------------------------------------------------------------------- rate limit
async def rate_limit(cli: httpx.AsyncClient, web: str, intentos: int = 15) -> Resultado:
    """El login devuelve 429 aunque cada intento falsifique ``X-Forwarded-For``.

    Cada intento usa un correo distinto, así que lo que frena es el límite por
    IP; si la API confiara en la IP que escribe el cliente, nunca llegaría el 429.

    Args:
        cli: Cliente HTTP.
        web: Base de la web (pasa por Vercel, como un navegador).
        intentos: Máximo de intentos antes de dar la prueba por fallida.

    Returns:
        OK si llega un 429 con ``Retry-After``.
    """
    nombre = "Rate limit a través de Vercel con X-Forwarded-For falso"
    for numero in range(1, intentos + 1):
        ip_falsa = f"203.0.113.{secrets.randbelow(250) + 1}"
        r, _ = await _login(cli, web, _correo_inexistente(), headers={"X-Forwarded-For": ip_falsa})
        if r.status_code == 429:
            if not r.headers.get("retry-after"):
                return _falla(nombre, "llegó 429 sin Retry-After")
            return _ok(nombre, f"429 en el intento {numero}, Retry-After {r.headers['retry-after']} s")
    return _falla(nombre, f"{intentos} intentos sin 429: el límite por IP no actúa o se salta")


# ----------------------------------------------------------------------------- informe
Comprobacion = Callable[[httpx.AsyncClient], Awaitable[Resultado]]


async def ejecutar(
    cli: httpx.AsyncClient,
    web: str,
    api: str,
    origen_legitimo: str,
    correo_existente: str | None,
    solo_api: bool = False,
) -> list[Resultado]:
    """Corre todas las comprobaciones en orden; el rate limit va al final.

    Args:
        cli: Cliente HTTP.
        web: Base de la web.
        api: Base de la API directa (sin Vercel).
        origen_legitimo: Origen de la web.
        correo_existente: Correo de una cuenta real, para las de enumeración.
        solo_api: Omite las comprobaciones propias de Vercel (cabeceras y HTTPS).

    Returns:
        Los resultados.
    """
    comprobaciones: list[Comprobacion] = []
    if not solo_api:
        comprobaciones += [lambda c: cabeceras_web(c, web), lambda c: https_obligatorio(c, web)]
    comprobaciones += [
        lambda c: cabeceras_api(c, api),
        lambda c: csrf_origen(c, web, origen_legitimo, "refresh"),
        lambda c: csrf_origen(c, web, origen_legitimo, "logout"),
        lambda c: cors_ajeno(c, web),
        lambda c: enumeracion_login(c, web, correo_existente),
        lambda c: enumeracion_recuperacion(c, web, correo_existente),
        lambda c: credencial_retirada(c, api),
        lambda c: rate_limit(c, web),
    ]
    resultados = []
    for comprobar in comprobaciones:
        try:
            resultados.append(await comprobar(cli))
        except httpx.HTTPError as exc:
            resultados.append(_falla("Conexión", f"{type(exc).__name__}: {exc}"))
    return resultados


def informe(resultados: list[Resultado], web: str, api: str) -> str:
    """Arma el informe en Markdown (sin correos ni tokens)."""
    fecha = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lineas = [
        "# SEC-11 · Pruebas automáticas de seguridad en dev",
        "",
        f"Fecha: {fecha}. Web: {web}. API: {api}.",
        "",
    ]
    for r in resultados:
        lineas.append(f"- **{r.estado}** · {r.nombre}: {r.detalle}")
    fallas = sum(r.estado == "FALLA" for r in resultados)
    avisos = sum(r.estado == "AVISO" for r in resultados)
    lineas += ["", f"Resumen: {len(resultados)} comprobaciones, {fallas} fallas, {avisos} avisos."]
    return "\n".join(lineas) + "\n"


async def _principal(args: argparse.Namespace) -> int:
    async with httpx.AsyncClient(timeout=30.0) as cli:
        resultados = await ejecutar(cli, args.web, args.api, args.web, args.correo_existente)
    texto = informe(resultados, args.web, args.api)
    print(texto)
    if args.salida:
        Path(args.salida).write_text(texto, encoding="utf-8")
    return 1 if any(r.estado == "FALLA" for r in resultados) else 0


def _correo(valor: str) -> str:
    """Rechaza correos mal escritos: la API respondería 422 y la prueba no serviría."""
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", valor) or "<" in valor:
        raise argparse.ArgumentTypeError(f"correo no válido: {valor!r} (usa el de tu cuenta real de dev)")
    return valor


def main() -> None:
    """Punto de entrada de la línea de comandos."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--web", default=WEB_DEV, help="URL de la web en Vercel")
    parser.add_argument("--api", default=API_DEV, help="URL de la API en Render")
    parser.add_argument("--correo-existente", type=_correo, help="correo de una cuenta real de dev (la tuya)")
    parser.add_argument("--salida", help="archivo donde guardar el informe")
    sys.exit(asyncio.run(_principal(parser.parse_args())))


if __name__ == "__main__":
    main()
