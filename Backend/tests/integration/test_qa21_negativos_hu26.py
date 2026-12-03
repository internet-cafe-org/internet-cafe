"""QA-21: casos negativos de la gestión de usuarios en el panel (HU-26).

Completa lo que ya prueba ``test_st_be02_admin_usuarios.py`` (permisos, 404, cuerpo
inválido, autobloqueo y el corte de sesiones al bloquear). Aquí se prueba lo que pasa
alrededor y después del cambio:

- la búsqueda es exacta: un correo o código parcial no devuelve a nadie (RF-ADM-05);
- parámetros fuera de rango y un id que no es UUID responden 422 (SRS §10.1);
- un usuario bloqueado no puede iniciar sesión ni renovar la sesión web, y el error no
  revela el bloqueo (RN-12, T-09);
- desbloquear no revive las sesiones web que el bloqueo revocó;
- un estudiante bloqueado no confirma un QR con el access token que aún tiene (RN-09);
- un administrador al que le quitan el rol pierde el acceso al panel (RF-ADM-08).

Los datos son ficticios. Las ayudas repiten las de ``test_st_be02_admin_usuarios.py``
para no modificar ese archivo.
"""

import secrets
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import settings
from app.database import obtener_base_datos
from app.jwt import create_access_token
from app.main import app
from app.models import (
    AccessSession,
    ChallengeStatus,
    LoginChallenge,
    User,
    UserRole,
    UserStatus,
)
from app.routers.auth import COOKIE_NAME
from app.services import pii, refresh_tokens
from app.services.challenges import hash_token
from app.services.passwords import hash_password

API = "/api/v1"
CORREO_ALUMNO = "qa21.alumno@test.invalid"
CODIGO_ALUMNO = "2026002601"
CLAVE_ALUMNO = "Qa21Alumno-" + str(2026)
CLAVE_INCORRECTA = "Qa21Incorrecta-" + str(2026)
CLAVE_INDICE = bytes(range(32)).hex()

Sesiones = async_sessionmaker[AsyncSession]


# ------------------------------------------------------------------------- Apoyo


def _aad(user_id: uuid.UUID, campo: str) -> str:
    return f"users.{campo}.{user_id}"


def _crear_usuario(
    email: str,
    nombre: str,
    *,
    clave: str = CLAVE_ALUMNO,
    student_code: str | None = None,
    role: UserRole = UserRole.student,
) -> User:
    """Usuario activo con datos personales cifrados y una contraseña real."""
    uid = uuid.uuid4()
    usuario = User(
        id=uid,
        email_ct=pii.proteger(email, aad=_aad(uid, "email_ct")),
        email_bidx=pii.indice_ciego(email),
        full_name_ct=pii.proteger(nombre, aad=_aad(uid, "full_name_ct")),
        password_hash=hash_password(clave),
        role=role,
        status=UserStatus.active,
        email_verified_at=datetime.now(UTC),
        privacy_consent_at=datetime.now(UTC),
    )
    if student_code is not None:
        usuario.student_code_ct = pii.proteger(student_code, aad=_aad(uid, "student_code_ct"))
        usuario.student_code_bidx = pii.indice_ciego(student_code)
    return usuario


def _cabecera(usuario: User, role: UserRole | None = None) -> dict[str, str]:
    """Access token del usuario; ``role`` permite emitirlo con un rol anterior."""
    rol = (role or usuario.role).value
    token = create_access_token(subject=str(usuario.id), role=rol)
    return {"Authorization": f"Bearer {token}"}


def _sin_instance(resp: Response) -> dict[str, Any]:
    cuerpo: dict[str, Any] = resp.json()
    cuerpo.pop("instance", None)
    return cuerpo


async def _guardar(sesiones: Sesiones, *usuarios: User) -> None:
    async with sesiones() as db:
        db.add_all(usuarios)
        await db.commit()


async def _patch(
    cliente: AsyncClient, admin: User, usuario: User, cuerpo: dict[str, str]
) -> Response:
    return await cliente.patch(
        f"{API}/admin/users/{usuario.id}", json=cuerpo, headers=_cabecera(admin)
    )


async def _emitir_refresh(sesiones: Sesiones, usuario: User) -> str:
    async with sesiones() as db:
        token = await refresh_tokens.emitir(db, usuario.id, "pytest")
        await db.commit()
    return token


async def _refrescar(cliente: AsyncClient, token: str) -> Response:
    cliente.cookies.clear()
    return await cliente.post(f"{API}/auth/refresh", headers={"Cookie": f"{COOKIE_NAME}={token}"})


async def _login(cliente: AsyncClient, correo: str, clave: str) -> Response:
    return await cliente.post(f"{API}/auth/login", json={"email": correo, "password": clave})


# ------------------------------------------------------------------------- Fixtures


@pytest.fixture(autouse=True)
def claves(monkeypatch: pytest.MonkeyPatch) -> None:
    """Claves ES256 efímeras e índice ciego para los datos cifrados."""
    clave = ec.generate_private_key(ec.SECP256R1())
    privada = clave.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    publica = (
        clave.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    monkeypatch.setattr(settings, "jwt_private_key", privada)
    monkeypatch.setattr(settings, "jwt_public_key", publica)
    monkeypatch.setattr(settings, "blind_index_key", CLAVE_INDICE)


@pytest.fixture
async def cliente(sesiones: Sesiones) -> AsyncIterator[AsyncClient]:
    async def _db() -> AsyncIterator[AsyncSession]:
        async with sesiones() as db:
            yield db

    app.dependency_overrides[obtener_base_datos] = _db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://testserver") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
async def admin(sesiones: Sesiones) -> User:
    usuario = _crear_usuario("qa21.admin@test.invalid", "Admin QA21", role=UserRole.admin)
    await _guardar(sesiones, usuario)
    return usuario


@pytest.fixture
async def alumno(sesiones: Sesiones) -> User:
    usuario = _crear_usuario(CORREO_ALUMNO, "Alumno QA21", student_code=CODIGO_ALUMNO)
    await _guardar(sesiones, usuario)
    return usuario


# ------------------------------------------------------------- Búsqueda (RF-ADM-05)


@pytest.mark.parametrize(
    "consulta",
    [
        {"email": "qa21.alumno"},
        {"email": "qa21.alumno@test"},
        {"email": "@test.invalid"},
        {"student_code": "20260026"},
        {"student_code": "2026002601 0"},
    ],
    ids=[
        "correo-sin-dominio",
        "correo-cortado",
        "solo-dominio",
        "codigo-cortado",
        "codigo-con-sufijo",
    ],
)
async def test_busqueda_parcial_no_encuentra_a_nadie(
    cliente: AsyncClient, admin: User, alumno: User, consulta: dict[str, str]
) -> None:
    resp = await cliente.get(f"{API}/admin/users", params=consulta, headers=_cabecera(admin))

    assert resp.status_code == 200
    assert resp.json()["total"] == 0
    assert resp.json()["items"] == []


@pytest.mark.parametrize(
    "consulta",
    [{"limit": "0"}, {"limit": "101"}, {"offset": "-1"}, {"email": "a" * 255}],
    ids=["limit-0", "limit-101", "offset-negativo", "correo-demasiado-largo"],
)
async def test_parametros_fuera_de_rango_dan_422(
    cliente: AsyncClient, admin: User, consulta: dict[str, str]
) -> None:
    resp = await cliente.get(f"{API}/admin/users", params=consulta, headers=_cabecera(admin))

    assert resp.status_code == 422
    assert resp.json()["code"] == "VALIDATION_ERROR"


async def test_editar_con_un_id_que_no_es_uuid_da_422(
    cliente: AsyncClient, sesiones: Sesiones, admin: User, alumno: User
) -> None:
    resp = await cliente.patch(
        f"{API}/admin/users/no-es-un-uuid", json={"status": "blocked"}, headers=_cabecera(admin)
    )

    assert resp.status_code == 422
    assert resp.json()["code"] == "VALIDATION_ERROR"
    async with sesiones() as db:
        guardado = await db.get(User, alumno.id)
    assert guardado is not None
    assert guardado.status == UserStatus.active


# ------------------------------------------------------ Después de bloquear (RN-12)


async def test_usuario_bloqueado_no_inicia_sesion_y_no_se_revela_el_bloqueo(
    cliente: AsyncClient, admin: User, alumno: User
) -> None:
    assert (await _patch(cliente, admin, alumno, {"status": "blocked"})).status_code == 200

    bloqueado = await _login(cliente, CORREO_ALUMNO, CLAVE_ALUMNO)
    clave_mala = await _login(cliente, "qa21.otro@test.invalid", CLAVE_INCORRECTA)

    assert bloqueado.status_code == clave_mala.status_code == 401
    assert bloqueado.json()["code"] == "AUTH_INVALID_CREDENTIALS"
    assert _sin_instance(bloqueado) == _sin_instance(clave_mala)


async def test_refresh_emitido_antes_del_bloqueo_ya_no_sirve(
    cliente: AsyncClient, sesiones: Sesiones, admin: User, alumno: User
) -> None:
    token = await _emitir_refresh(sesiones, alumno)
    assert (await _patch(cliente, admin, alumno, {"status": "blocked"})).status_code == 200

    resp = await _refrescar(cliente, token)

    assert resp.status_code == 401
    assert resp.json()["code"] == "AUTH_INVALID_CREDENTIALS"


async def test_desbloquear_no_revive_las_sesiones_web_revocadas(
    cliente: AsyncClient, sesiones: Sesiones, admin: User, alumno: User
) -> None:
    token = await _emitir_refresh(sesiones, alumno)
    assert (await _patch(cliente, admin, alumno, {"status": "blocked"})).status_code == 200
    assert (await _patch(cliente, admin, alumno, {"status": "active"})).status_code == 200

    viejo = await _refrescar(cliente, token)
    nuevo = await _login(cliente, CORREO_ALUMNO, CLAVE_ALUMNO)

    assert viejo.status_code == 401
    assert nuevo.status_code == 200  # puede volver a entrar, pero con una sesión nueva


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Defecto: /scan/claim solo valida el access token (require_user) y no el estado de la "
        "cuenta; un estudiante bloqueado confirma un QR (201) y abre un acceso durante los "
        "10 min que dura su token. Viola RN-09 y deja sin efecto el bloqueo de RN-12"
    ),
)
async def test_estudiante_bloqueado_no_confirma_un_qr_con_su_token_vigente(
    cliente: AsyncClient, sesiones: Sesiones, admin: User, alumno: User, datos: Any
) -> None:
    """El access token dura 10 min; bloquear no debe dejarle abrir accesos en ese tiempo."""
    cabecera_previa = _cabecera(alumno)  # token emitido antes del bloqueo
    token_qr = secrets.token_urlsafe(32)
    async with sesiones() as db:
        db.add(
            LoginChallenge(
                machine_id=datos.pc01.id,
                token_hash=hash_token(token_qr),
                status=ChallengeStatus.pending,
                expires_at=datetime.now(UTC) + timedelta(seconds=60),
            )
        )
        await db.commit()
    assert (await _patch(cliente, admin, alumno, {"status": "blocked"})).status_code == 200

    resp = await cliente.post(
        f"{API}/scan/claim", json={"token": token_qr}, headers=cabecera_previa
    )

    assert resp.status_code in {401, 403}
    async with sesiones() as db:
        abiertas = await db.scalar(
            select(func.count())
            .select_from(AccessSession)
            .where(AccessSession.user_id == alumno.id)
        )
        reto = await db.scalar(
            select(LoginChallenge).where(LoginChallenge.token_hash == hash_token(token_qr))
        )
    assert abiertas == 0
    assert reto is not None
    assert reto.status == ChallengeStatus.pending


# ----------------------------------------------- Después de quitar el rol (RF-ADM-08)


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Defecto: require_admin solo revisa el rol del access token; un administrador al que "
        "le quitan el rol sigue entrando a /admin (200) hasta que vence su token (10 min)"
    ),
)
async def test_admin_degradado_pierde_el_acceso_al_panel(
    cliente: AsyncClient, sesiones: Sesiones, admin: User
) -> None:
    """Un token de admin emitido antes de quitarle el rol no debe seguir abriendo /admin."""
    otro = _crear_usuario("qa21.otro.admin@test.invalid", "Otro Admin QA21", role=UserRole.admin)
    await _guardar(sesiones, otro)
    cabecera_previa = _cabecera(otro, role=UserRole.admin)
    assert (await _patch(cliente, admin, otro, {"role": "student"})).status_code == 200

    resp = await cliente.get(f"{API}/admin/users", headers=cabecera_previa)

    assert resp.status_code == 403
    assert resp.json()["code"] == "FORBIDDEN"
