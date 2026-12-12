"""Comprobaciones automáticas de la pre-aceptación en dev (QA-15).

Cubre la parte de los casos de QA-08 (docs/qa/plan-aceptacion.md) que no necesita
cuenta, celular ni equipo enrolado: que la API y la web de dev respondan, que lo
protegido pida credenciales, que el registro valide (E-01, pasos 2 a 4) y que el
despliegue tenga las rutas de develop. El resto se ejecuta a mano con la hoja
docs/qa/pre-aceptacion-dev.md.

No usa credenciales y no crea datos: solo hace lecturas y peticiones que la API
debe rechazar. Los registros de prueba llevan un correo de un dominio .invalid
(RFC 6761) y siempre un dato inválido más, para que nunca se cree una cuenta
aunque el dominio no se valide.

    python -m tools.pre_aceptacion_dev
    python -m tools.pre_aceptacion_dev --api https://<api> --web https://<web>

Escribe una fila por comprobación, lista para pegar en la hoja de resultados, y
termina con código 1 si alguna falla.
"""

import argparse
import secrets
import sys
from collections.abc import Callable
from dataclasses import dataclass

import httpx

API_DEV = "https://internet-cafe-tq03.onrender.com"
WEB_DEV = "https://internet-cafe-dev.vercel.app"

# Render free suspende el servicio; la primera petición puede tardar en despertarlo.
TIMEOUT_SEGUNDOS = 90.0

CORREO_PRUEBA = "qa15@pre-aceptacion.invalid"
ORIGEN_AJENO = "https://ajeno.invalid"

# Rutas de develop que el despliegue de dev debe tener para ejecutar los casos.
RUTAS_ESPERADAS = (
    "/api/v1/auth/register",
    "/api/v1/scan/preview",
    "/api/v1/scan/claim",
    "/api/v1/me/sessions",
    "/api/v1/admin/sessions",
    "/api/v1/admin/sessions/export",
    "/api/v1/admin/users",
    "/api/v1/admin/users/{user_id}",
)

RUTAS_WEB = ("/", "/s", "/register", "/admin/users")


@dataclass(frozen=True)
class Resultado:
    """Resultado de una comprobación."""

    id: str
    caso: str
    descripcion: str
    pasa: bool
    detalle: str


@dataclass(frozen=True)
class Comprobacion:
    """Una comprobación: qué caso cubre y la función que la evalúa."""

    id: str
    caso: str
    descripcion: str
    evaluar: Callable[[httpx.Client, str, str], tuple[bool, str]]


def _clave(largo: int) -> str:
    """Contraseña de prueba al azar del largo pedido; ninguna queda escrita en el código."""
    return secrets.token_urlsafe(largo)[:largo]


def _registro(**cambios: object) -> dict[str, object]:
    """Cuerpo de registro con correo .invalid y los cambios pedidos."""
    cuerpo: dict[str, object] = {
        "email": CORREO_PRUEBA,
        "student_code": "QA15-0001",
        "full_name": "Prueba QA",
        "password": _clave(16),
        "privacy_consent": True,
    }
    cuerpo.update(cambios)
    return cuerpo


def _campos_con_error(respuesta: httpx.Response) -> set[str]:
    """Campos que la API marca en un 422 (formato problem+json del contrato)."""
    try:
        errores = respuesta.json().get("errors") or []
    except ValueError:
        return set()
    return {str(e.get("field", "")) for e in errores if isinstance(e, dict)}


def _rechaza_campo(respuesta: httpx.Response, campo: str) -> tuple[bool, str]:
    campos = _campos_con_error(respuesta)
    pasa = respuesta.status_code == 422 and campo in campos
    return pasa, f"HTTP {respuesta.status_code}; campos con error: {', '.join(sorted(campos)) or 'ninguno'}"


def _estado(respuesta: httpx.Response, esperado: int) -> tuple[bool, str]:
    return respuesta.status_code == esperado, f"HTTP {respuesta.status_code} (se espera {esperado})"


def _salud(cliente: httpx.Client, api: str, _web: str) -> tuple[bool, str]:
    r = cliente.get(f"{api}/healthz")
    pasa = r.status_code == 200 and r.json().get("status") == "ok"
    return pasa, f"HTTP {r.status_code}"


def _lista(cliente: httpx.Client, api: str, _web: str) -> tuple[bool, str]:
    r = cliente.get(f"{api}/readyz")
    cuerpo = r.json() if r.status_code == 200 else {}
    pasa = r.status_code == 200 and cuerpo.get("database") == "connected"
    return pasa, f"HTTP {r.status_code}; base de datos: {cuerpo.get('database', 'sin dato')}"


def _rutas(cliente: httpx.Client, api: str, _web: str) -> tuple[bool, str]:
    r = cliente.get(f"{api}/openapi.json")
    if r.status_code != 200:
        return False, f"HTTP {r.status_code} en /openapi.json"
    contrato = r.json()
    faltan = [ruta for ruta in RUTAS_ESPERADAS if ruta not in contrato.get("paths", {})]
    version = contrato.get("info", {}).get("version", "sin versión")
    if faltan:
        return False, f"versión {version}; faltan {', '.join(faltan)}"
    return True, f"versión {version}; están las {len(RUTAS_ESPERADAS)} rutas"


def _me_sin_token(cliente: httpx.Client, api: str, _web: str) -> tuple[bool, str]:
    return _estado(cliente.get(f"{api}/api/v1/me"), 401)


def _admin_sin_token(cliente: httpx.Client, api: str, _web: str) -> tuple[bool, str]:
    return _estado(cliente.get(f"{api}/api/v1/admin/sessions"), 401)


def _equipo_sin_firma(cliente: httpx.Client, api: str, _web: str) -> tuple[bool, str]:
    return _estado(cliente.post(f"{api}/api/v1/machine/heartbeat", json={}), 401)


def _origen_ajeno(cliente: httpx.Client, api: str, _web: str) -> tuple[bool, str]:
    return _estado(cliente.post(f"{api}/api/v1/auth/refresh", headers={"Origin": ORIGEN_AJENO}), 403)


def _dominio_no_permitido(cliente: httpx.Client, api: str, _web: str) -> tuple[bool, str]:
    # Contraseña corta a propósito: si el dominio no se valida, igual no se crea la cuenta.
    r = cliente.post(f"{api}/api/v1/auth/register", json=_registro(password=_clave(5)))
    return _rechaza_campo(r, "body.email")


def _clave_de_9(cliente: httpx.Client, api: str, _web: str) -> tuple[bool, str]:
    r = cliente.post(f"{api}/api/v1/auth/register", json=_registro(password=_clave(9)))
    return _rechaza_campo(r, "body.password")


def _sin_consentimiento(cliente: httpx.Client, api: str, _web: str) -> tuple[bool, str]:
    r = cliente.post(f"{api}/api/v1/auth/register", json=_registro(privacy_consent=False))
    return _rechaza_campo(r, "body.privacy_consent")


def _web(cliente: httpx.Client, _api: str, web: str) -> tuple[bool, str]:
    fallas: list[str] = []
    for ruta in RUTAS_WEB:
        r = cliente.get(f"{web}{ruta}")
        if r.status_code != 200 or "text/html" not in r.headers.get("content-type", ""):
            fallas.append(f"{ruta} HTTP {r.status_code}")
    if fallas:
        return False, "; ".join(fallas)
    return True, f"{len(RUTAS_WEB)} rutas responden HTML"


COMPROBACIONES = (
    Comprobacion("API-01", "Entorno", "La API de dev responde /healthz", _salud),
    Comprobacion("API-02", "Entorno", "La API de dev llega a la base (/readyz)", _lista),
    Comprobacion("API-03", "Entorno", "Dev tiene las rutas de develop", _rutas),
    Comprobacion("API-04", "E-02", "/me sin token responde 401", _me_sin_token),
    Comprobacion("API-05", "E-05, E-06", "El panel sin token responde 401", _admin_sin_token),
    Comprobacion("API-06", "E-02", "Un latido sin firma del equipo responde 401", _equipo_sin_firma),
    Comprobacion("API-07", "E-04", "/auth/refresh rechaza un origen ajeno (403)", _origen_ajeno),
    Comprobacion("E01-2", "E-01 · 2", "El registro rechaza un dominio no permitido", _dominio_no_permitido),
    Comprobacion("E01-3", "E-01 · 3", "El registro rechaza una contraseña de 9 caracteres", _clave_de_9),
    Comprobacion(
        "E01-4", "E-01 · 4", "El registro exige aceptar el tratamiento de datos", _sin_consentimiento
    ),
    Comprobacion("WEB-01", "E-01, E-02", "La web de dev sirve sus rutas", _web),
)


def ejecutar(cliente: httpx.Client, api: str, web: str) -> list[Resultado]:
    """Corre todas las comprobaciones; un error de red cuenta como falla.

    Args:
        cliente: Cliente HTTP.
        api: URL base de la API, sin "/" final.
        web: URL base de la web, sin "/" final.

    Returns:
        Un resultado por comprobación, en orden.
    """
    resultados: list[Resultado] = []
    for c in COMPROBACIONES:
        try:
            pasa, detalle = c.evaluar(cliente, api, web)
        except (httpx.HTTPError, ValueError) as error:
            pasa, detalle = False, f"error: {type(error).__name__}"
        resultados.append(Resultado(c.id, c.caso, c.descripcion, pasa, detalle))
    return resultados


def fila(resultado: Resultado) -> str:
    """Fila de la tabla de la hoja de resultados.

    Args:
        resultado: Resultado de una comprobación.

    Returns:
        La fila en Markdown.
    """
    estado = "pasa" if resultado.pasa else "falla"
    return f"| {resultado.id} | {resultado.caso} | {resultado.descripcion} | {estado} | {resultado.detalle} |"


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de la línea de comandos.

    Args:
        argv: Argumentos; por defecto los del proceso.

    Returns:
        0 si todas las comprobaciones pasan, 1 si alguna falla.
    """
    parser = argparse.ArgumentParser(description="Comprobaciones automáticas de la pre-aceptación en dev.")
    parser.add_argument("--api", default=API_DEV)
    parser.add_argument("--web", default=WEB_DEV)
    args = parser.parse_args(argv)

    with httpx.Client(timeout=TIMEOUT_SEGUNDOS, follow_redirects=False) as cliente:
        resultados = ejecutar(cliente, args.api.rstrip("/"), args.web.rstrip("/"))

    sys.stdout.write("| Id | Caso | Comprobación | Resultado | Detalle |\n|---|---|---|---|---|\n")
    for resultado in resultados:
        sys.stdout.write(f"{fila(resultado)}\n")
    return 0 if all(r.pasa for r in resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
