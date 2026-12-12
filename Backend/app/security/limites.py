"""Rate limit por cuenta y por IP (SEC-09, SRS §12.2).

Cubre ``/auth/*``, ``/scan/claim`` y ``/machine/enroll``. Primero se limita por
cuenta y luego por IP, cada uno con una ventana deslizante de 60 s. El refresh
solo se limita por su propio token: no cuenta para el límite por IP, para que
varias pestañas detrás de la misma red no se bloqueen entre sí.

El estado vive en memoria: Render dev corre con un solo worker (OPS-03). Las
claves de cuenta se guardan como SHA-256, nunca el correo en claro.

**IP del cliente.** Detrás de proxies, la IP real está en ``X-Forwarded-For``.
Solo se confía en los saltos que agregan los proxies propios, y su número
depende de la ruta: la web pasa por Vercel y Render (``RATE_LIMIT_SALTOS_WEB``)
y el escritorio va directo a Render (``RATE_LIMIT_SALTOS_EQUIPO``). Se toma la
entrada que está ``saltos`` posiciones antes del final; lo que el cliente haya
escrito más a la izquierda se ignora.

Render agrega sus propios saltos (Cloudflare y su balanceador), y en dev la
posición dejó de ser estable (defecto de SEC-11). Por eso se puede nombrar una
cabecera que pone el borde y el cliente no controla
(``RATE_LIMIT_CABECERA_IP_WEB`` / ``RATE_LIMIT_CABECERA_IP_EQUIPO``); si llega,
tiene prioridad. ``RATE_LIMIT_DIAGNOSTICO=true`` registra la forma de esas
cabeceras sin escribir ninguna IP, para elegir la configuración.
"""

import hashlib
import hmac
import math
import secrets
import time
from collections import deque
from enum import Enum
from threading import Lock

from fastapi import Request

from app.config import settings
from app.errors import AppError, ErrorCode
from app.logger import obtener_logger

logger = obtener_logger("limites")

VENTANA_S = 60.0
OTP_ENVIO_MAX_POR_HORA = 3
OTP_ENVIO_VENTANA_S = 3600.0


class Origen(Enum):
    """Por dónde llega la petición, para saber cuántos saltos de proxy confiar."""

    WEB = "web"
    EQUIPO = "equipo"


class LimitadorVentana:
    """Contador de ventana deslizante en memoria."""

    def __init__(self) -> None:
        """Crea el limitador vacío."""
        self._marcas: dict[str, deque[float]] = {}
        self._candado = Lock()

    def registrar(
        self,
        clave: str,
        limite: int,
        ahora: float | None = None,
        ventana_s: float = VENTANA_S,
    ) -> int:
        """Cuenta una petición y dice cuánto esperar si se pasó del límite.

        Args:
            clave: Identificador de lo que se limita (cuenta, IP o token).
            limite: Peticiones permitidas en la ventana.
            ahora: Reloj monótono en segundos; solo para las pruebas.
            ventana_s: Duración de la ventana deslizante en segundos.

        Returns:
            0 si la petición se permite; si no, los segundos para ``Retry-After``.
        """
        ahora = time.monotonic() if ahora is None else ahora
        with self._candado:
            marcas = self._marcas.setdefault(clave, deque())
            while marcas and marcas[0] <= ahora - ventana_s:
                marcas.popleft()
            if len(marcas) >= limite:
                return max(1, math.ceil(marcas[0] + ventana_s - ahora))
            marcas.append(ahora)
            return 0

    def reiniciar(self) -> None:
        """Olvida todos los contadores (pruebas y reinicios)."""
        with self._candado:
            self._marcas.clear()


limitador = LimitadorVentana()


def _huella(valor: str) -> str:
    """Resume un identificador para no guardarlo en claro.

    Args:
        valor: Correo, token o código.

    Returns:
        SHA-256 en hex del valor normalizado.
    """
    return hashlib.sha256(valor.strip().lower().encode("utf-8")).hexdigest()


# Cabeceras de IP que el diagnóstico revisa, además de X-Forwarded-For.
CABECERAS_DIAGNOSTICO = (
    "true-client-ip",
    "cf-connecting-ip",
    "x-real-ip",
    "x-vercel-forwarded-for",
    "x-forwarded-host",
)
_LLAVE_HUELLA_IP = secrets.token_bytes(32)


def _huella_ip(valor: str) -> str:
    """Huella corta de una IP para el diagnóstico, irreversible fuera del proceso.

    Usa HMAC con una llave aleatoria que vive solo en memoria: permite ver si dos
    peticiones traen el mismo valor sin poder recuperar la IP desde el log.

    Args:
        valor: IP o valor de cabecera.

    Returns:
        Ocho caracteres hexadecimales.
    """
    return hmac.new(_LLAVE_HUELLA_IP, valor.encode("utf-8"), hashlib.sha256).hexdigest()[:8]


def _diagnosticar(request: Request, origen: Origen, ruta: str, elegida: str) -> None:
    """Registra la forma de las cabeceras de IP, sin ninguna IP en claro.

    Args:
        request: Petición entrante.
        origen: Origen con el que se eligió la IP.
        ruta: Grupo de rutas limitado.
        elegida: IP que usó el límite.
    """
    reenviada = request.headers.get("x-forwarded-for", "")
    ips = [ip.strip() for ip in reenviada.split(",") if ip.strip()]
    logger.info(
        "Diagnóstico de IP",
        extra={
            "datos": {
                "evento": "seguridad.ip_diagnostico",
                "ruta": ruta,
                "origen": origen.value,
                "xff_entradas": len(ips),
                "xff_huellas": [_huella_ip(ip) for ip in ips],
                "cabeceras": {
                    nombre: _huella_ip(request.headers[nombre])
                    for nombre in CABECERAS_DIAGNOSTICO
                    if nombre in request.headers
                },
                "socket": _huella_ip(request.client.host) if request.client else None,
                "elegida": _huella_ip(elegida),
            }
        },
    )


def ip_del_cliente(request: Request, origen: Origen) -> str:
    """Obtiene la IP del cliente respetando solo los saltos de proxy confiables.

    Args:
        request: Petición entrante.
        origen: ``WEB`` (Vercel + Render) o ``EQUIPO`` (solo Render).

    Returns:
        La IP de la cabecera del borde si está configurada y llega; si no, la de
        ``X-Forwarded-For`` según los saltos, o la del socket si faltan saltos.
    """
    cabecera = (
        settings.rate_limit_cabecera_ip_web
        if origen is Origen.WEB
        else settings.rate_limit_cabecera_ip_equipo
    ).strip().lower()
    if cabecera:
        valor = request.headers.get(cabecera, "").split(",")[0].strip()
        if valor:
            return valor
    saltos = (
        settings.rate_limit_saltos_web if origen is Origen.WEB else settings.rate_limit_saltos_equipo
    )
    reenviada = request.headers.get("x-forwarded-for", "")
    ips = [ip.strip() for ip in reenviada.split(",") if ip.strip()]
    if saltos > 0 and len(ips) >= saltos:
        return ips[-saltos]
    return request.client.host if request.client else "desconocida"


def _rechazar(espera: int, tipo: str, ruta: str) -> None:
    """Lanza el 429 con ``Retry-After`` y lo registra sin datos personales.

    Args:
        espera: Segundos que hay que esperar.
        tipo: ``cuenta``, ``ip`` o ``token``.
        ruta: Grupo de rutas que se limitó.

    Raises:
        AppError: Siempre, ``RATE_LIMITED``.
    """
    logger.warning(
        "Rate limit",
        extra={"datos": {"evento": "seguridad.rate_limit", "por": tipo, "ruta": ruta}},
    )
    raise AppError(ErrorCode.RATE_LIMITED, headers={"Retry-After": str(espera)})


def limitar(
    request: Request,
    ruta: str,
    *,
    cuenta: str | None = None,
    origen: Origen = Origen.WEB,
    contar_ip: bool = True,
) -> None:
    """Aplica el rate limit de una petición: primero por cuenta y luego por IP.

    No hace nada si ``RATE_LIMIT_ENABLED`` es ``false``.

    Args:
        request: Petición entrante, para leer la IP.
        ruta: Grupo de rutas (p. ej. ``auth.login``); los contadores son por grupo.
        cuenta: Correo, id de usuario, token o código que identifica la cuenta.
        origen: De dónde llega la petición, para los saltos de ``X-Forwarded-For``.
        contar_ip: ``False`` para que no cuente en el límite por IP (refresh).

    Raises:
        AppError: 429 ``RATE_LIMITED`` con ``Retry-After`` si se superó un límite.
    """
    if not settings.rate_limit_enabled:
        return
    if cuenta:
        espera = limitador.registrar(f"{ruta}:cuenta:{_huella(cuenta)}", settings.rate_limit_por_cuenta)
        if espera:
            _rechazar(espera, "cuenta", ruta)
    if contar_ip:
        ip = ip_del_cliente(request, origen)
        if settings.rate_limit_diagnostico:
            _diagnosticar(request, origen, ruta, ip)
        espera = limitador.registrar(f"{ruta}:ip:{ip}", settings.rate_limit_por_ip)
        if espera:
            _rechazar(espera, "ip", ruta)


def limitar_envio_otp(
    ruta: str,
    correo: str,
    *,
    limite: int = OTP_ENVIO_MAX_POR_HORA,
    ventana_s: float = OTP_ENVIO_VENTANA_S,
) -> None:
    """Aplica el máximo de envíos de OTP por hora para un correo (RF-AUT-03).

    Args:
        ruta: Identificador del flujo (p. ej. ``auth.resend_code``).
        correo: Correo normalizado de la cuenta.
        limite: Cantidad máxima de envíos permitidos en la ventana.
        ventana_s: Duración de la ventana en segundos.

    Raises:
        AppError: 429 ``RATE_LIMITED`` con ``Retry-After`` si supera el límite.
    """
    espera = limitador.registrar(
        f"{ruta}:hora:{_huella(correo)}",
        limite,
        ventana_s=ventana_s,
    )
    if espera:
        _rechazar(espera, "cuenta", ruta)
