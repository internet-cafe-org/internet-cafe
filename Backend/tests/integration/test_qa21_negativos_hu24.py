"""QA-21: casos negativos de verificación de correo y recuperación de contraseña (HU-24).

Completa lo que ya prueban ``test_auth_otp.py`` (ST-SEC-01) y ``test_auth_registro_login.py``
(código usado, inválido o vencido, 5 intentos, límites de envío y login sin verificar). Aquí:

- un código solo sirve para su propósito (verificar o restablecer);
- una petición inválida (contraseña fuera de política, código mal formado o campos
  desconocidos) responde 422 sin gastar el código ni contar un intento (SRS §10.1);
- la contraseña incorrecta en una cuenta sin verificar no revela su estado (RF-AUT-05, T-09);
- una cuenta bloqueada no puede usar un código emitido antes del bloqueo (RN-12);
- restablecer con un correo inexistente responde igual que con un código incorrecto (T-09);
- el código nunca aparece en los logs ni en claro en la base (RNF-PRI-03, SRS §12.7).

Los datos son ficticios. Las fixtures ``claves`` y ``cliente`` repiten las de
``test_auth_otp.py`` para no modificar ese archivo.
"""

import logging
from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import settings
from app.database import obtener_base_datos
from app.logger import NOMBRE_RAIZ
from app.main import app
from app.models import EmailCode, EmailCodePurpose, EmailOutbox, User, UserStatus
from app.services import otp
from app.services.passwords import verify_password

RUTA = "/api/v1/auth"
CORREO = "qa21.estudiante@test.invalid"
CLAVE_INICIAL = "Qa21Inicial-" + str(2026)
CLAVE_NUEVA = "Qa21Nueva-" + str(2026) + "-ok"
CLAVE_INCORRECTA = "Qa21Incorrecta-" + str(2026)
CLAVE_INDICE = bytes(range(32)).hex()
CLAVE_OTP = bytes([0xAB] * 32).hex()
# Códigos que emite la API, en orden: así la prueba no depende del azar.
CODIGOS = ["135791", "246802", "357913", "468024", "579135", "680246"]

Sesiones = async_sessionmaker[AsyncSession]


# ------------------------------------------------------------------------- Fixtures


@pytest.fixture
def claves(monkeypatch: pytest.MonkeyPatch) -> None:
    """Llaves ES256, índice ciego y llave HMAC del OTP; exige verificar el correo."""
    clave = ec.generate_private_key(ec.SECP256R1())
    privada = clave.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    publica = (
        clave.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
    monkeypatch.setattr(settings, "jwt_private_key", privada)
    monkeypatch.setattr(settings, "jwt_public_key", publica)
    monkeypatch.setattr(settings, "blind_index_key", CLAVE_INDICE)
    monkeypatch.setattr(settings, "otp_hmac_key", CLAVE_OTP)
    monkeypatch.setattr(settings, "allowed_email_domains", "")
    monkeypatch.setattr(settings, "require_email_verification", True)


@pytest.fixture
def codigos(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Hace que la API emita los códigos de ``CODIGOS`` en orden y devuelve los emitidos."""
    pendientes = iter(CODIGOS)
    emitidos: list[str] = []

    def _siguiente() -> str:
        codigo = next(pendientes)
        emitidos.append(codigo)
        return codigo

    monkeypatch.setattr(otp, "generar_codigo", _siguiente)
    return emitidos


@pytest.fixture
async def cliente(sesiones: Sesiones, claves: None) -> AsyncIterator[AsyncClient]:
    async def _db() -> AsyncIterator[AsyncSession]:
        async with sesiones() as db:
            yield db

    app.dependency_overrides[obtener_base_datos] = _db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://testserver") as c:
        yield c
    app.dependency_overrides.clear()


class _Capturador(logging.Handler):
    """Guarda los registros del logger de la API, que no se propaga al logger raíz."""

    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.registros: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.registros.append(record)


@pytest.fixture
def logs() -> Iterator[_Capturador]:
    capturador = _Capturador()
    raiz = logging.getLogger(NOMBRE_RAIZ)
    raiz.addHandler(capturador)
    yield capturador
    raiz.removeHandler(capturador)


# ------------------------------------------------------------------------- Apoyo


async def _registrar(cliente: AsyncClient) -> None:
    resp = await cliente.post(
        f"{RUTA}/register",
        json={
            "email": CORREO,
            "student_code": "2026002101",
            "full_name": "Estudiante QA21",
            "password": CLAVE_INICIAL,
            "privacy_consent": True,
        },
    )
    assert resp.status_code == 202


async def _registrar_activo(cliente: AsyncClient, codigos: list[str]) -> None:
    """Registra la cuenta y la verifica con el primer código emitido."""
    await _registrar(cliente)
    verificar = await cliente.post(
        f"{RUTA}/verify-email", json={"email": CORREO, "code": codigos[0]}
    )
    assert verificar.status_code == 204


async def _pedir_recuperacion(cliente: AsyncClient, codigos: list[str]) -> str:
    """Pide un código de recuperación y devuelve el que emitió la API."""
    antes = len(codigos)
    resp = await cliente.post(f"{RUTA}/password/forgot", json={"email": CORREO})
    assert resp.status_code == 202
    assert len(codigos) == antes + 1
    return codigos[-1]


async def _usuario(sesiones: Sesiones) -> User:
    async with sesiones() as db:
        usuario: User | None = await db.scalar(select(User))
    assert usuario is not None
    return usuario


async def _codigo(sesiones: Sesiones, proposito: EmailCodePurpose) -> EmailCode:
    async with sesiones() as db:
        registro: EmailCode | None = await db.scalar(
            select(EmailCode)
            .where(EmailCode.purpose == proposito)
            .order_by(EmailCode.created_at.desc())
            .limit(1)
        )
    assert registro is not None
    return registro


async def _bloquear(sesiones: Sesiones) -> None:
    async with sesiones() as db:
        usuario = await db.scalar(select(User))
        assert usuario is not None
        usuario.status = UserStatus.blocked
        await db.commit()


def _sin_instance(resp: Response) -> dict[str, Any]:
    """Cuerpo del error sin ``instance``, que cambia con la URL pedida."""
    cuerpo: dict[str, Any] = resp.json()
    cuerpo.pop("instance", None)
    return cuerpo


# ---------------------------------------------------------- Un código, un propósito


async def test_codigo_de_recuperacion_no_verifica_el_correo(
    cliente: AsyncClient, sesiones: Sesiones, codigos: list[str]
) -> None:
    await _registrar_activo(cliente, codigos)
    codigo_reset = await _pedir_recuperacion(cliente, codigos)

    resp = await cliente.post(f"{RUTA}/verify-email", json={"email": CORREO, "code": codigo_reset})

    # Se rechaza (el código exacto lo revisa la prueba siguiente) sin tocar el de recuperación
    assert 400 <= resp.status_code < 500
    assert resp.json()["code"].startswith("OTP_")
    registro = await _codigo(sesiones, EmailCodePurpose.reset_password)
    assert registro.consumed_at is None
    assert registro.attempts == 0
    # Sigue sirviendo para lo suyo
    reset = await cliente.post(
        f"{RUTA}/password/reset",
        json={"email": CORREO, "code": codigo_reset, "new_password": CLAVE_NUEVA},
    )
    assert reset.status_code == 204


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Defecto: otp.consumir_otp revisa si el último código está usado, agotado o vencido "
        "antes de comparar el código enviado; con cualquier código, una cuenta ya verificada "
        "responde 409 y un correo inexistente 400, lo que revela qué cuentas existen (T-09)"
    ),
)
async def test_verificar_cuenta_ya_verificada_no_revela_que_existe(
    cliente: AsyncClient, codigos: list[str]
) -> None:
    await _registrar_activo(cliente, codigos)
    codigo_cualquiera = "000000"

    verificada = await cliente.post(
        f"{RUTA}/verify-email", json={"email": CORREO, "code": codigo_cualquiera}
    )
    inexistente = await cliente.post(
        f"{RUTA}/verify-email", json={"email": "nadie.qa21@test.invalid", "code": codigo_cualquiera}
    )

    assert verificada.status_code == inexistente.status_code == 400
    assert _sin_instance(verificada) == _sin_instance(inexistente)


async def test_codigo_de_verificacion_no_restablece_la_contrasena(
    cliente: AsyncClient, sesiones: Sesiones, codigos: list[str]
) -> None:
    await _registrar(cliente)
    codigo_verificacion = codigos[0]

    resp = await cliente.post(
        f"{RUTA}/password/reset",
        json={"email": CORREO, "code": codigo_verificacion, "new_password": CLAVE_NUEVA},
    )

    assert resp.status_code == 400
    assert resp.json()["code"] == "OTP_INVALID"
    usuario = await _usuario(sesiones)
    assert usuario.status == UserStatus.pending_verification
    assert verify_password(CLAVE_INICIAL, usuario.password_hash)
    registro = await _codigo(sesiones, EmailCodePurpose.verify_email)
    assert registro.consumed_at is None
    # Sigue sirviendo para verificar
    verificar = await cliente.post(
        f"{RUTA}/verify-email", json={"email": CORREO, "code": codigo_verificacion}
    )
    assert verificar.status_code == 204


# ------------------------------------------- Peticiones inválidas: 422 sin gastar el código


async def test_contrasena_fuera_de_politica_no_gasta_el_codigo(
    cliente: AsyncClient, sesiones: Sesiones, codigos: list[str]
) -> None:
    await _registrar_activo(cliente, codigos)
    codigo_reset = await _pedir_recuperacion(cliente, codigos)

    corta = await cliente.post(
        f"{RUTA}/password/reset",
        json={"email": CORREO, "code": codigo_reset, "new_password": "nueve-ch9"},
    )

    assert corta.status_code == 422
    assert corta.json()["code"] == "VALIDATION_ERROR"
    registro = await _codigo(sesiones, EmailCodePurpose.reset_password)
    assert registro.consumed_at is None
    assert registro.attempts == 0
    reset = await cliente.post(
        f"{RUTA}/password/reset",
        json={"email": CORREO, "code": codigo_reset, "new_password": CLAVE_NUEVA},
    )
    assert reset.status_code == 204


# El contrato pide 6 dígitos 0-9, pero el patrón ``^\d{6}$`` de Pydantic acepta cualquier
# dígito Unicode: la petición pasa la validación y gasta uno de los 5 intentos del dueño.
_DIGITOS_NO_ASCII = pytest.mark.xfail(
    strict=True,
    reason="Defecto: VerificarCorreoEntrada acepta dígitos no ASCII; debe exigir [0-9]{6}",
)
# 135791 escrito con dígitos arábigos orientales (U+0660...) y de ancho completo (U+FF10...)
_ARABIGOS = "".join(chr(0x0660 + d) for d in (1, 3, 5, 7, 9, 1))
_ANCHO_COMPLETO = "".join(chr(0xFF10 + d) for d in (1, 3, 5, 7, 9, 1))


@pytest.mark.parametrize(
    "codigo_mal",
    [
        "12a456",
        "12345",
        "1234567",
        " 13579",
        pytest.param(_ARABIGOS, marks=_DIGITOS_NO_ASCII, id="arabigos"),
        pytest.param(_ANCHO_COMPLETO, marks=_DIGITOS_NO_ASCII, id="ancho-completo"),
    ],
)
async def test_codigo_mal_formado_se_rechaza_sin_contar_intento(
    cliente: AsyncClient, sesiones: Sesiones, codigos: list[str], codigo_mal: str
) -> None:
    await _registrar(cliente)

    resp = await cliente.post(f"{RUTA}/verify-email", json={"email": CORREO, "code": codigo_mal})

    assert resp.status_code == 422
    assert resp.json()["code"] == "VALIDATION_ERROR"
    registro = await _codigo(sesiones, EmailCodePurpose.verify_email)
    assert registro.attempts == 0
    assert (await _usuario(sesiones)).status == UserStatus.pending_verification


@pytest.mark.parametrize(
    ("ruta", "extra"),
    [
        ("verify-email", {"status": "active"}),
        ("resend-code", {"purpose": "reset_password"}),
        ("password/forgot", {"role": "admin"}),
        ("password/reset", {"user_id": "00000000-0000-0000-0000-000000000000"}),
    ],
)
async def test_campos_desconocidos_se_rechazan(
    cliente: AsyncClient,
    sesiones: Sesiones,
    codigos: list[str],
    ruta: str,
    extra: dict[str, str],
) -> None:
    await _registrar(cliente)
    cuerpos: dict[str, dict[str, str]] = {
        "verify-email": {"email": CORREO, "code": codigos[0]},
        "resend-code": {"email": CORREO},
        "password/forgot": {"email": CORREO},
        "password/reset": {"email": CORREO, "code": codigos[0], "new_password": CLAVE_NUEVA},
    }

    resp = await cliente.post(f"{RUTA}/{ruta}", json=cuerpos[ruta] | extra)

    assert resp.status_code == 422
    assert resp.json()["code"] == "VALIDATION_ERROR"
    usuario = await _usuario(sesiones)
    assert usuario.status == UserStatus.pending_verification
    assert verify_password(CLAVE_INICIAL, usuario.password_hash)
    assert len(codigos) == 1  # ni resend ni forgot emitieron otro código


# ------------------------------------------------------- Sin revelar el estado de la cuenta


async def test_contrasena_incorrecta_en_cuenta_sin_verificar_no_revela_el_estado(
    cliente: AsyncClient, codigos: list[str]
) -> None:
    await _registrar(cliente)

    sin_verificar = await cliente.post(
        f"{RUTA}/login", json={"email": CORREO, "password": CLAVE_INCORRECTA}
    )
    inexistente = await cliente.post(
        f"{RUTA}/login", json={"email": "nadie.qa21@test.invalid", "password": CLAVE_INCORRECTA}
    )

    assert sin_verificar.status_code == inexistente.status_code == 401
    assert sin_verificar.json()["code"] == "AUTH_INVALID_CREDENTIALS"
    assert _sin_instance(sin_verificar) == _sin_instance(inexistente)


async def test_restablecer_con_correo_inexistente_responde_igual_que_codigo_incorrecto(
    cliente: AsyncClient, codigos: list[str]
) -> None:
    await _registrar_activo(cliente, codigos)
    codigo_reset = await _pedir_recuperacion(cliente, codigos)
    codigo_malo = "000000" if codigo_reset != "000000" else "999999"

    codigo_incorrecto = await cliente.post(
        f"{RUTA}/password/reset",
        json={"email": CORREO, "code": codigo_malo, "new_password": CLAVE_NUEVA},
    )
    correo_inexistente = await cliente.post(
        f"{RUTA}/password/reset",
        json={
            "email": "nadie.qa21@test.invalid",
            "code": codigo_reset,
            "new_password": CLAVE_NUEVA,
        },
    )

    assert codigo_incorrecto.status_code == correo_inexistente.status_code == 400
    assert _sin_instance(codigo_incorrecto) == _sin_instance(correo_inexistente)


# ------------------------------------------------------------ Cuenta bloqueada (RN-12)


async def test_cuenta_bloqueada_no_restablece_con_un_codigo_previo(
    cliente: AsyncClient, sesiones: Sesiones, codigos: list[str]
) -> None:
    await _registrar_activo(cliente, codigos)
    codigo_reset = await _pedir_recuperacion(cliente, codigos)
    await _bloquear(sesiones)

    resp = await cliente.post(
        f"{RUTA}/password/reset",
        json={"email": CORREO, "code": codigo_reset, "new_password": CLAVE_NUEVA},
    )

    assert resp.status_code == 400
    assert resp.json()["code"] == "OTP_INVALID"
    usuario = await _usuario(sesiones)
    assert usuario.status == UserStatus.blocked
    assert verify_password(CLAVE_INICIAL, usuario.password_hash)
    assert (await _codigo(sesiones, EmailCodePurpose.reset_password)).consumed_at is None


async def test_cuenta_bloqueada_no_se_activa_con_un_codigo_previo(
    cliente: AsyncClient, sesiones: Sesiones, codigos: list[str]
) -> None:
    await _registrar(cliente)
    await _bloquear(sesiones)

    resp = await cliente.post(f"{RUTA}/verify-email", json={"email": CORREO, "code": codigos[0]})

    assert resp.status_code == 400
    assert resp.json()["code"] == "OTP_INVALID"
    usuario = await _usuario(sesiones)
    assert usuario.status == UserStatus.blocked
    assert usuario.email_verified_at is None


async def test_cuenta_bloqueada_no_recibe_codigos_nuevos(
    cliente: AsyncClient, sesiones: Sesiones, codigos: list[str]
) -> None:
    await _registrar_activo(cliente, codigos)
    await _bloquear(sesiones)

    reenvio = await cliente.post(f"{RUTA}/resend-code", json={"email": CORREO})
    recuperacion = await cliente.post(f"{RUTA}/password/forgot", json={"email": CORREO})

    assert reenvio.status_code == recuperacion.status_code == 202
    assert len(codigos) == 1  # solo el del registro


# ------------------------------------------------------ El código nunca queda en claro


async def test_el_codigo_no_aparece_en_logs_ni_en_claro_en_la_base(
    cliente: AsyncClient, sesiones: Sesiones, codigos: list[str], logs: _Capturador
) -> None:
    await _registrar_activo(cliente, codigos)
    codigo_reset = await _pedir_recuperacion(cliente, codigos)
    reset = await cliente.post(
        f"{RUTA}/password/reset",
        json={"email": CORREO, "code": codigo_reset, "new_password": CLAVE_NUEVA},
    )
    assert reset.status_code == 204

    # Sin registros la prueba no probaría nada: el capturador debe ver los eventos de auth
    assert logs.registros
    texto_logs = "\n".join(f"{r.getMessage()} {vars(r)}" for r in logs.registros)
    async with sesiones() as db:
        hashes = list((await db.scalars(select(EmailCode.code_hash))).all())
        cargas = [c for c in (await db.scalars(select(EmailOutbox.payload_ct))).all() if c]
    for codigo in codigos:
        assert codigo not in texto_logs
        assert all(codigo.encode() not in h for h in hashes)
        assert all(codigo.encode() not in c for c in cargas)
    assert CLAVE_NUEVA not in texto_logs
