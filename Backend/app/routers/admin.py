"""Funciones de administración (contrato v0.2 / BE-18, SRS §10.3).

Denegación por defecto: `require_admin` va a nivel de router, así que ninguna ruta
nueva queda abierta por olvido. Las respuestas de administración nunca incluyen
`password_hash`, tokens, claves del equipo ni el código de estudiante completo.
"""

import csv
import io
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, null, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import defer
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import audit
from app.config import settings
from app.crypto import sha256_digest
from app.database import obtener_base_datos
from app.errors import AppError, ErrorCode
from app.models import (
    AccessSession,
    AuditActorType,
    ChallengeStatus,
    EnrollmentCode,
    Lab,
    LoginChallenge,
    Machine,
    MachineMode,
    MachineStatus,
    SessionEndReason,
    User,
    UserRole,
    UserStatus,
)
from app.security.dependencies import CurrentUser, require_admin
from app.logger import obtener_logger
from app.services import challenges, pii, sesiones, usuarios

logger = obtener_logger("admin")

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])

# Máximo de filas que devuelve la exportación CSV; si hay más, se avisa en la respuesta.
LIMITE_FILAS_CSV = 10_000

# Vigencia del código de enrolamiento (contrato, sección 5).
VIGENCIA_CODIGO_ENROLAMIENTO = timedelta(hours=24)


# ------------------------------------------------------------------------- esquemas
class LabCreate(BaseModel):
    """Cuerpo de ``POST /admin/labs``."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=80)
    building: str | None = Field(default=None, max_length=80)


class LabItem(BaseModel):
    """Sala en las respuestas de administración."""

    id: uuid.UUID
    name: str
    building: str | None = None


class LabsPage(BaseModel):
    """Página de salas."""

    items: list[LabItem]
    total: int
    limit: int
    offset: int


class LabPatch(BaseModel):
    """Cuerpo de `PATCH /admin/labs/{id}`: editar nombre o edificio."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=80)
    building: str | None = Field(default=None, max_length=80)

    @model_validator(mode="after")
    def _al_menos_un_campo(self) -> "LabPatch":
        if not self.model_fields_set:
            raise ValueError("Envía al menos un campo para modificar.")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("El nombre no puede ser null.")
        return self


class MachineCreate(BaseModel):
    """Cuerpo de `POST /admin/machines`: crear un equipo."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    code: str = Field(min_length=1, max_length=40)
    lab_id: uuid.UUID | None = None
    mode: MachineMode = MachineMode.passive


class MachinePatch(BaseModel):
    """Edición de un equipo: sala, modo o estado (activar/deshabilitar)."""

    model_config = ConfigDict(extra="forbid")

    lab_id: uuid.UUID | None = None
    mode: MachineMode | None = None
    status: Literal["active", "disabled"] | None = None

    @model_validator(mode="after")
    def _al_menos_un_campo(self) -> "MachinePatch":
        if not self.model_fields_set:
            raise ValueError("Envía al menos un campo para modificar.")
        return self


class MachineItem(BaseModel):
    """Equipo con su estado, para el panel de administración."""

    id: uuid.UUID
    code: str
    hostname: str | None = None
    lab_id: uuid.UUID | None = None
    lab: str | None = None
    status: MachineStatus
    mode: MachineMode
    app_version: str | None = None
    enrolled_at: datetime | None = None
    last_seen_at: datetime | None = None


class MachinesPage(BaseModel):
    """Página de equipos."""

    items: list[MachineItem]
    total: int
    limit: int
    offset: int


class EnrollmentCodeResponse(BaseModel):
    """Código de enrolamiento mostrado una sola vez."""

    machine_id: uuid.UUID
    code: str
    expires_at: datetime


class AdminUserInfo(BaseModel):
    """Estudiante de un acceso, con el código enmascarado."""

    id: uuid.UUID
    full_name: str
    student_code_masked: str


class AdminSessionItem(BaseModel):
    """Acceso en la consulta del administrador."""

    id: uuid.UUID
    user: AdminUserInfo
    machine_code: str
    lab: str
    started_at: datetime
    last_heartbeat_at: datetime
    ended_at: datetime | None = None
    end_reason: SessionEndReason | None = None
    duration_s: int | None = None


class AdminSessionsPage(BaseModel):
    """Página de accesos."""

    items: list[AdminSessionItem]
    total: int
    limit: int
    offset: int


class AdminSessionResponse(BaseModel):
    """Respuesta del cierre forzado de un acceso."""

    session: AdminSessionItem


# ------------------------------------------------------------------------- ayudas
def _item_sesion(
    sesion: AccessSession, usuario: User | None, machine_code: str, lab: str | None
) -> AdminSessionItem:
    nombre, codigo = sesiones.datos_estudiante(usuario)
    return AdminSessionItem(
        id=sesion.id,
        user=AdminUserInfo(id=sesion.user_id, full_name=nombre, student_code_masked=codigo),
        machine_code=machine_code,
        lab=lab or sesiones.LAB_SIN_ASIGNAR,
        started_at=sesion.started_at,
        last_heartbeat_at=sesion.last_heartbeat_at,
        ended_at=sesion.ended_at,
        end_reason=sesion.end_reason,
        duration_s=sesiones.duracion_s(sesion.started_at, sesion.ended_at),
    )


def _consulta_sesiones(*condiciones: Any):
    return (
        select(AccessSession, User, Machine.code, Lab.name)
        # ST-SEC-03: svc_admin no puede leer password_hash (SRS §12.8)
        .options(defer(User.password_hash, raiseload=True))
        .join(Machine, Machine.id == AccessSession.machine_id)
        .join(User, User.id == AccessSession.user_id)
        .outerjoin(Lab, Lab.id == Machine.lab_id)
        .where(*condiciones)
    )


def _filtros_sesiones(
    machine_code: str | None,
    lab_id: uuid.UUID | None,
    state: Literal["active", "ended"] | None,
    started_from: datetime | None,
    started_to: datetime | None,
    student: str | None,
) -> list[Any]:
    """Construye las condiciones para filtrar sesiones (compartido entre GET y CSV).

    Args:
        machine_code: Código exacto del equipo, si se filtra.
        lab_id: Sala del equipo, si se filtra.
        state: ``active`` (sin cerrar) o ``ended`` (cerrada), si se filtra.
        started_from: Inicio mínimo, incluido. Sin zona horaria se toma como UTC.
        started_to: Inicio máximo, excluido. Sin zona horaria se toma como UTC.
        student: Correo o código exacto del estudiante; se busca por índice ciego.

    Returns:
        Lista de condiciones para unir con AND en el ``where``. La consulta que las
        use debe unir ``Machine`` y ``User``.
    """
    started_from, started_to = _utc(started_from), _utc(started_to)
    condiciones: list[Any] = []
    if machine_code is not None:
        condiciones.append(Machine.code == machine_code)
    if lab_id is not None:
        condiciones.append(Machine.lab_id == lab_id)
    if state == "active":
        condiciones.append(AccessSession.ended_at.is_(None))
    elif state == "ended":
        condiciones.append(AccessSession.ended_at.is_not(None))
    if started_from is not None:
        condiciones.append(AccessSession.started_at >= started_from)
    if started_to is not None:
        condiciones.append(AccessSession.started_at < started_to)
    if student is not None:
        bidx = pii.indice_ciego(student)
        condiciones.append(
            (User.email_bidx == bidx) | (User.student_code_bidx == bidx)
        )
    return condiciones


def _utc(momento: datetime | None) -> datetime | None:
    """Una fecha sin zona horaria se interpreta como UTC (asyncpg exige fechas con zona)."""
    if momento is not None and momento.tzinfo is None:
        return momento.replace(tzinfo=timezone.utc)
    return momento


def _item_equipo(machine: Machine, lab_name: str | None) -> MachineItem:
    return MachineItem(
        id=machine.id,
        code=machine.code,
        hostname=machine.hostname,
        lab_id=machine.lab_id,
        lab=lab_name,
        status=machine.status,
        mode=machine.mode,
        app_version=machine.app_version,
        enrolled_at=machine.enrolled_at,
        last_seen_at=machine.last_seen_at,
    )


async def _bloquear_equipo(db: AsyncSession, machine_id: uuid.UUID) -> Machine:
    """Lee el equipo con ``FOR UPDATE``, el primer paso del orden de bloqueos.

    Args:
        db: Sesión de base de datos.
        machine_id: Id del equipo.

    Returns:
        El equipo bloqueado, con su estado actual.

    Raises:
        AppError: ``NOT_FOUND`` si el equipo no existe.
    """
    machine = (
        await db.execute(
            select(Machine)
            .where(Machine.id == machine_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if machine is None:
        raise AppError(ErrorCode.NOT_FOUND, detail="El equipo no existe.")
    return machine


async def _invalidar_codigos(db: AsyncSession, machine_id: uuid.UUID, ahora: datetime) -> None:
    """Marca como usados los códigos de enrolamiento pendientes del equipo.

    Quien llama debe tener bloqueado el equipo (``_bloquear_equipo``): así no se
    cruza con ``services.enrolamiento.enrolar``.

    Args:
        db: Sesión de base de datos.
        machine_id: Equipo dueño de los códigos.
        ahora: Momento de la invalidación.
    """
    await db.execute(
        update(EnrollmentCode)
        .where(EnrollmentCode.machine_id == machine_id, EnrollmentCode.used_at.is_(None))
        .values(used_at=ahora)
        .execution_options(synchronize_session=False)
    )


def _neutralizar_formula(valor: str | None) -> str:
    """Antepone una comilla si el valor empieza con un carácter peligroso para Excel.

    Evita la inyección de fórmulas en el CSV: Excel interpreta como fórmula las
    celdas que empiezan con ``=``, ``+``, ``-``, ``@``, tabulador o retorno de carro.

    Args:
        valor: Texto de la celda, o ``None``.

    Returns:
        El texto listo para escribir, o cadena vacía si no hay valor.
    """
    if not valor:
        return ""
    if valor[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{valor}"
    return valor


# ------------------------------------------------------------------------- salas
@router.get("/labs", response_model=LabsPage)
async def listar_salas(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(obtener_base_datos),
) -> LabsPage:
    """Lista las salas en orden alfabético, paginadas.

    Args:
        limit: Máximo de salas por página (1 a 100).
        offset: Salas que se saltan.
        db: Sesión de base de datos.

    Returns:
        La página de salas con el total.
    """
    total = (await db.execute(select(func.count()).select_from(Lab))).scalar_one()
    salas = (
        await db.execute(select(Lab).order_by(Lab.name).limit(limit).offset(offset))
    ).scalars().all()
    return LabsPage(
        items=[LabItem(id=s.id, name=s.name, building=s.building) for s in salas],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/labs", response_model=LabItem, status_code=201)
async def crear_sala(
    body: LabCreate,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(obtener_base_datos),
) -> LabItem:
    """Crea una sala y la audita.

    Args:
        body: Nombre y edificio de la sala.
        admin: Administrador autenticado.
        db: Sesión de base de datos.

    Returns:
        La sala creada.

    Raises:
        AppError: ``CONFLICT`` si ya existe una sala con ese nombre.
    """
    existente = (
        await db.execute(select(Lab.id).where(Lab.name == body.name))
    ).scalar_one_or_none()
    if existente is not None:
        raise AppError(ErrorCode.CONFLICT, detail="Ya existe una sala con ese nombre.")
    sala = Lab(name=body.name, building=body.building)
    db.add(sala)
    try:
        await db.flush()
    except IntegrityError:
        # Carrera con otra petición que creó el mismo nombre entre el SELECT y el INSERT
        await db.rollback()
        raise AppError(ErrorCode.CONFLICT, detail="Ya existe una sala con ese nombre.") from None
    await audit(
        db,
        actor_type=AuditActorType.user,
        actor_id=admin.id,
        action="lab_created",
        target_type="lab",
        target_id=sala.id,
    )
    await db.commit()
    return LabItem(id=sala.id, name=sala.name, building=sala.building)


@router.patch("/labs/{lab_id}", response_model=LabItem)
async def editar_sala(
    lab_id: uuid.UUID,
    body: LabPatch,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(obtener_base_datos),
) -> LabItem:
    """Edita el nombre o el edificio de una sala existente.

    Args:
        lab_id: UUID de la sala a editar.
        body: Campos a modificar (name y/o building).
        admin: Administrador autenticado.
        db: Sesión de base de datos.

    Returns:
        La sala con los datos actualizados.

    Raises:
        AppError: `NOT_FOUND` si la sala no existe.
        AppError: `CONFLICT` si el nuevo nombre ya lo usa otra sala.
    """
    sala = (
        await db.execute(
            select(Lab).where(Lab.id == lab_id).with_for_update()
        )
    ).scalar_one_or_none()
    if sala is None:
        raise AppError(ErrorCode.NOT_FOUND, detail="La sala no existe.")

    if body.name is not None and body.name != sala.name:
        duplicado = (
            await db.execute(
                select(Lab.id).where(Lab.name == body.name, Lab.id != lab_id)
            )
        ).scalar_one_or_none()
        if duplicado is not None:
            raise AppError(ErrorCode.CONFLICT, detail="Ya existe una sala con ese nombre.")
        sala.name = body.name

    if "building" in body.model_fields_set:
        sala.building = body.building

    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise AppError(ErrorCode.CONFLICT, detail="Ya existe una sala con ese nombre.") from None

    await audit(
        db,
        actor_type=AuditActorType.user,
        actor_id=admin.id,
        action="lab_updated",
        target_type="lab",
        target_id=sala.id,
        metadata_info={"fields": sorted(body.model_fields_set)},
    )
    await db.commit()
    return LabItem(id=sala.id, name=sala.name, building=sala.building)


# ------------------------------------------------------------------------- equipos
@router.post("/machines", response_model=MachineItem, status_code=201)
async def crear_equipo(
    body: MachineCreate,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(obtener_base_datos),
) -> MachineItem:
    """Crea un equipo en estado `pending_enrollment` y lo audita.

    Args:
        body: Código, sala y modo inicial del equipo.
        admin: Administrador autenticado.
        db: Sesión de base de datos.

    Returns:
        El equipo creado con todos sus campos.

    Raises:
        AppError: `CONFLICT` si ya existe un equipo con ese código.
        AppError: `NOT_FOUND` si la sala indicada no existe.
    """
    if body.lab_id is not None:
        if (await db.execute(select(Lab.id).where(Lab.id == body.lab_id))).scalar_one_or_none() is None:
            raise AppError(ErrorCode.NOT_FOUND, detail="La sala no existe.")

    existente = (
        await db.execute(select(Machine.id).where(Machine.code == body.code))
    ).scalar_one_or_none()
    if existente is not None:
        raise AppError(ErrorCode.CONFLICT, detail="Ya existe un equipo con ese código.")

    equipo = Machine(
        code=body.code,
        lab_id=body.lab_id,
        mode=body.mode,
        status=MachineStatus.pending_enrollment,
    )
    db.add(equipo)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise AppError(ErrorCode.CONFLICT, detail="Ya existe un equipo con ese código.") from None

    await audit(
        db,
        actor_type=AuditActorType.user,
        actor_id=admin.id,
        action="machine_created",
        target_type="machine",
        target_id=equipo.id,
    )
    # Consultar el nombre de la sala para incluirlo en la respuesta
    lab_name = None
    if equipo.lab_id is not None:
        lab_name = (
            await db.execute(select(Lab.name).where(Lab.id == equipo.lab_id))
        ).scalar_one_or_none()
    await db.commit()
    return _item_equipo(equipo, lab_name)


@router.get("/machines", response_model=MachinesPage)
async def listar_equipos(
    lab_id: uuid.UUID | None = None,
    status: MachineStatus | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(obtener_base_datos),
) -> MachinesPage:
    """Lista los equipos con su estado, filtrados por sala o estado y paginados.

    Args:
        lab_id: Sala, si se filtra.
        status: Estado, si se filtra.
        limit: Máximo de equipos por página (1 a 100).
        offset: Equipos que se saltan.
        db: Sesión de base de datos.

    Returns:
        La página de equipos con el total.
    """
    condiciones: list[Any] = []
    if lab_id is not None:
        condiciones.append(Machine.lab_id == lab_id)
    if status is not None:
        condiciones.append(Machine.status == status)
    total = (
        await db.execute(select(func.count()).select_from(Machine).where(*condiciones))
    ).scalar_one()
    filas = await db.execute(
        select(Machine, Lab.name)
        .outerjoin(Lab, Lab.id == Machine.lab_id)
        .where(*condiciones)
        .order_by(Machine.code)
        .limit(limit)
        .offset(offset)
    )
    return MachinesPage(
        items=[_item_equipo(m, lab) for m, lab in filas.all()],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch("/machines/{machine_id}", response_model=MachineItem)
async def editar_equipo(
    machine_id: uuid.UUID,
    body: MachinePatch,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(obtener_base_datos),
) -> MachineItem:
    """Edita sala, modo o estado de un equipo.

    Deshabilitar un equipo (RN-08) cancela sus retos pendientes y cierra su sesión
    abierta con `admin_forced`. El equipo se bloquea primero con FOR UPDATE: respeta el
    orden de bloqueos de `services.challenges` (equipo -> retos -> sesiones).

    Activar un equipo deshabilitado que no tiene clave lo deja en `pending_enrollment`.
    """
    machine = await _bloquear_equipo(db, machine_id)

    cambios = sorted(body.model_fields_set)
    if "lab_id" in body.model_fields_set and body.lab_id is not None:
        if (await db.execute(select(Lab.id).where(Lab.id == body.lab_id))).scalar_one_or_none() is None:
            raise AppError(ErrorCode.NOT_FOUND, detail="La sala no existe.")
    if "lab_id" in body.model_fields_set:
        machine.lab_id = body.lab_id
    if body.mode is not None:
        machine.mode = body.mode

    if body.status is not None:
        nuevo = MachineStatus(body.status)
        if nuevo == MachineStatus.active and machine.enrolled_at is None:
            if machine.status != MachineStatus.disabled:
                raise AppError(
                    ErrorCode.CONFLICT,
                    detail="El equipo aún no se enroló; no se puede activar.",
                )
            # Deshabilitado y sin clave (revocada o nunca enrolada): se rehabilita para
            # enrolarlo de nuevo, sin dejarlo `active` sin credenciales.
            nuevo = MachineStatus.pending_enrollment
        if nuevo == MachineStatus.disabled and machine.status != MachineStatus.disabled:
            ahora = challenges.ahora()
            await db.execute(
                update(LoginChallenge)
                .where(
                    LoginChallenge.machine_id == machine.id,
                    LoginChallenge.status == ChallengeStatus.pending,
                )
                .values(status=ChallengeStatus.cancelled)
                .execution_options(synchronize_session=False)
            )
            cerrada = await sesiones.cerrar_sesion_de_equipo(
                db, machine.id, SessionEndReason.admin_forced, ahora
            )
            if cerrada is not None:
                await sesiones.auditar_cierre(
                    db,
                    actor_type=AuditActorType.user,
                    actor_id=admin.id,
                    session_id=cerrada,
                    motivo=SessionEndReason.admin_forced,
                )
        machine.status = nuevo

    await audit(
        db,
        actor_type=AuditActorType.user,
        actor_id=admin.id,
        action="machine_updated",
        target_type="machine",
        target_id=machine.id,
        metadata_info={"fields": cambios},
    )
    await db.flush()
    lab_name = None
    if machine.lab_id is not None:
        lab_name = (
            await db.execute(select(Lab.name).where(Lab.id == machine.lab_id))
        ).scalar_one_or_none()
    item = _item_equipo(machine, lab_name)
    await db.commit()
    return item


@router.post(
    "/machines/{machine_id}/enrollment-code",
    response_model=EnrollmentCodeResponse,
    status_code=201,
)
async def generar_codigo_enrolamiento(
    machine_id: uuid.UUID,
    response: Response,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(obtener_base_datos),
) -> EnrollmentCodeResponse:
    """Genera un código de enrolamiento de un solo uso, válido durante 24 horas.

    Los códigos anteriores que el equipo no haya usado dejan de servir. La base guarda
    solo el hash; el código se ve únicamente en esta respuesta, que no se cachea.

    Args:
        machine_id: Id del equipo.
        response: Respuesta, para marcarla como no cacheable.
        admin: Administrador autenticado.
        db: Sesión de base de datos.

    Returns:
        El código en claro y su vencimiento.

    Raises:
        AppError: ``NOT_FOUND`` si el equipo no existe; ``CONFLICT`` si está
            deshabilitado.
    """
    machine = await _bloquear_equipo(db, machine_id)
    if machine.status == MachineStatus.disabled:
        raise AppError(
            ErrorCode.CONFLICT,
            detail="No se puede generar un código para un equipo deshabilitado.",
        )

    ahora = challenges.ahora()
    await _invalidar_codigos(db, machine.id, ahora)

    codigo = f"ENR-{secrets.token_urlsafe(24)}"
    vence = ahora + VIGENCIA_CODIGO_ENROLAMIENTO
    db.add(
        EnrollmentCode(
            machine_id=machine.id,
            code_hash=sha256_digest(codigo),
            created_by=admin.id,
            expires_at=vence,
        )
    )
    await audit(
        db,
        actor_type=AuditActorType.user,
        actor_id=admin.id,
        action="machine_enrollment_code_created",
        target_type="machine",
        target_id=machine.id,
        metadata_info={"expires_at": vence.isoformat()},
    )
    await db.commit()

    response.headers["Cache-Control"] = "no-store"
    return EnrollmentCodeResponse(machine_id=machine.id, code=codigo, expires_at=vence)


@router.post("/machines/{machine_id}/revoke-key", response_model=MachineItem)
async def revocar_clave_equipo(
    machine_id: uuid.UUID,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(obtener_base_datos),
) -> MachineItem:
    """Revoca la clave del equipo y exige un nuevo enrolamiento.

    Invalida sus códigos pendientes, cancela sus retos y cierra su sesión abierta con
    `admin_forced`. Un equipo deshabilitado conserva ese estado (RN-08); los demás
    quedan en `pending_enrollment`. Es idempotente. Respeta el orden de bloqueos de
    `services.challenges` (equipo -> códigos -> retos -> sesiones).

    Args:
        machine_id: Id del equipo.
        admin: Administrador autenticado.
        db: Sesión de base de datos.

    Returns:
        El equipo sin credenciales, con su estado actual.

    Raises:
        AppError: ``NOT_FOUND`` si el equipo no existe.
    """
    machine = await _bloquear_equipo(db, machine_id)
    ahora = challenges.ahora()
    await _invalidar_codigos(db, machine.id, ahora)

    await db.execute(
        update(LoginChallenge)
        .where(
            LoginChallenge.machine_id == machine.id,
            LoginChallenge.status == ChallengeStatus.pending,
        )
        .values(status=ChallengeStatus.cancelled)
        .execution_options(synchronize_session=False)
    )
    cerrada = await sesiones.cerrar_sesion_de_equipo(
        db, machine.id, SessionEndReason.admin_forced, ahora
    )
    if cerrada is not None:
        await sesiones.auditar_cierre(
            db,
            actor_type=AuditActorType.user,
            actor_id=admin.id,
            session_id=cerrada,
            motivo=SessionEndReason.admin_forced,
        )

    # Elimina la clave pública del equipo: su firma deja de valer.
    # `null()` y no None: en una columna JSONB, None guardaría el JSON `null`.
    machine.public_key_jwk = null()
    machine.key_thumbprint = None
    machine.enrolled_at = None
    if machine.status != MachineStatus.disabled:
        machine.status = MachineStatus.pending_enrollment

    await audit(
        db,
        actor_type=AuditActorType.user,
        actor_id=admin.id,
        action="machine_key_revoked",
        target_type="machine",
        target_id=machine.id,
        metadata_info={"status": machine.status.value},
    )
    await db.flush()

    lab_name = None
    if machine.lab_id is not None:
        lab_name = (
            await db.execute(select(Lab.name).where(Lab.id == machine.lab_id))
        ).scalar_one_or_none()
    item = _item_equipo(machine, lab_name)
    await db.commit()
    return item


# ------------------------------------------------------------------------- sesiones
@router.get("/sessions", response_model=AdminSessionsPage)
async def consultar_sesiones(
    machine_code: str | None = Query(default=None, max_length=40),
    lab_id: uuid.UUID | None = None,
    state: Literal["active", "ended"] | None = None,
    started_from: datetime | None = None,
    started_to: datetime | None = None,
    student: str | None = Query(default=None, max_length=80, description="Correo o código exacto del estudiante"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(obtener_base_datos),
) -> AdminSessionsPage:
    """Consulta de accesos con filtros y paginación estricta (limit ≤ 100)."""
    condiciones = _filtros_sesiones(machine_code, lab_id, state, started_from, started_to, student)
    total = (
        await db.execute(
            select(func.count())
            .select_from(AccessSession)
            .join(Machine, Machine.id == AccessSession.machine_id)
            .join(User, User.id == AccessSession.user_id)
            .where(*condiciones)
        )
    ).scalar_one()
    filas = await db.execute(
        _consulta_sesiones(*condiciones)
        .order_by(AccessSession.started_at.desc(), AccessSession.id)
        .limit(limit)
        .offset(offset)
    )
    return AdminSessionsPage(
        items=[_item_sesion(s, u, codigo, lab) for s, u, codigo, lab in filas.all()],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/sessions/{session_id}/end", response_model=AdminSessionResponse)
async def cerrar_sesion_forzada(
    session_id: uuid.UUID,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(obtener_base_datos),
) -> AdminSessionResponse:
    """Cierre forzado (`admin_forced`). Idempotente: si ya estaba cerrada la devuelve igual.

    El equipo se entera en su próximo latido (≤ 60 s).
    """
    motivo = SessionEndReason.admin_forced
    cerrada = await sesiones.cerrar_sesion_abierta(db, session_id, motivo, challenges.ahora())
    if cerrada:
        await sesiones.auditar_cierre(
            db,
            actor_type=AuditActorType.user,
            actor_id=admin.id,
            session_id=session_id,
            motivo=motivo,
        )
    fila = (await db.execute(_consulta_sesiones(AccessSession.id == session_id))).first()
    if fila is None:
        raise AppError(ErrorCode.SESSION_NOT_FOUND, detail="La sesión no existe.")
    sesion, usuario, codigo, lab = fila
    item = _item_sesion(sesion, usuario, codigo, lab)
    await db.commit()
    return AdminSessionResponse(session=item)


# ------------------------------------------------------------------------- exportación CSV
@router.get("/sessions/export")
async def exportar_sesiones_csv(
    machine_code: str | None = Query(default=None, max_length=40),
    lab_id: uuid.UUID | None = None,
    state: Literal["active", "ended"] | None = None,
    started_from: datetime | None = None,
    started_to: datetime | None = None,
    student: str | None = Query(default=None, max_length=80, description="Correo o código exacto del estudiante"),
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(obtener_base_datos),
) -> Response:
    """Exporta los accesos filtrados a un archivo CSV (UTF-8 con BOM).

    Las fechas se convierten a la zona horaria definida en `settings.csv_timezone`.
    El archivo trae como máximo `LIMITE_FILAS_CSV` filas; si hay más, se corta y se
    avisa con la cabecera `X-Export-Truncated: true`.

    Args:
        machine_code: Código exacto del equipo, si se filtra.
        lab_id: Sala del equipo, si se filtra.
        state: ``active`` o ``ended``, si se filtra.
        started_from: Inicio mínimo, incluido.
        started_to: Inicio máximo, excluido.
        student: Correo o código exacto del estudiante, si se filtra.
        admin: Administrador autenticado.
        db: Sesión de base de datos.

    Returns:
        El CSV como descarga adjunta (``accesos.csv``).
    """
    condiciones = _filtros_sesiones(machine_code, lab_id, state, started_from, started_to, student)

    # Se pide una fila de más para saber si el resultado se cortó
    filas = await db.execute(
        _consulta_sesiones(*condiciones)
        .order_by(AccessSession.started_at.desc(), AccessSession.id)
        .limit(LIMITE_FILAS_CSV + 1)
    )
    filas_datos = filas.all()
    truncado = len(filas_datos) > LIMITE_FILAS_CSV
    if truncado:
        filas_datos = filas_datos[:LIMITE_FILAS_CSV]

    # Auditoría
    await audit(
        db,
        actor_type=AuditActorType.user,
        actor_id=admin.id,
        action="admin_export_csv",
        target_type="session",
        target_id=None,
        metadata_info={
            "filas": len(filas_datos),
            "truncado": truncado,
            "filtros": {
                "machine_code": machine_code,
                "lab_id": str(lab_id) if lab_id else None,
                "state": state,
                "started_from": started_from.isoformat() if started_from else None,
                "started_to": started_to.isoformat() if started_to else None,
                "has_student": student is not None,  # No guardamos el valor del estudiante
            },
        },
    )
    await db.commit()

    tz = ZoneInfo(settings.csv_timezone)

    output = io.StringIO()
    # BOM de UTF-8 para Excel
    output.write("\ufeff")

    # SRS: separador coma, 8 columnas exactas
    writer = csv.writer(output, delimiter=",", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(["Estudiante", "Código", "Equipo", "Sala", "Inicio", "Fin", "Duración (min)", "Motivo de cierre"])

    for sesion, usuario, codigo, lab in filas_datos:
        nombre, codigo_enmascarado = sesiones.datos_estudiante(usuario)

        # Formateamos las fechas
        inicio_local = sesion.started_at.astimezone(tz).strftime("%Y-%m-%d %H:%M:%S")
        fin_local = sesion.ended_at.astimezone(tz).strftime("%Y-%m-%d %H:%M:%S") if sesion.ended_at else ""

        # Duración en minutos (vacía si no ha terminado)
        duracion_s = sesiones.duracion_s(sesion.started_at, sesion.ended_at)
        duracion_min = round(duracion_s / 60) if duracion_s is not None else ""

        motivo = sesion.end_reason.value if sesion.end_reason else ""

        writer.writerow(
            [
                _neutralizar_formula(nombre),
                _neutralizar_formula(codigo_enmascarado),
                _neutralizar_formula(codigo),
                _neutralizar_formula(lab or sesiones.LAB_SIN_ASIGNAR),
                inicio_local,
                fin_local,
                duracion_min,
                motivo,
            ]
        )

    cabeceras = {"Content-Disposition": 'attachment; filename="accesos.csv"'}
    if truncado:
        cabeceras["X-Export-Truncated"] = "true"
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers=cabeceras,
    )


# ------------------------------------------------------------------------- usuarios
class AdminUserItem(BaseModel):
    """Usuario en las respuestas de administración (ST-BE-02)."""

    id: uuid.UUID
    email: str
    full_name: str
    student_code_masked: str
    role: UserRole
    status: UserStatus
    created_at: datetime


class AdminUsersPage(BaseModel):
    """Página de usuarios."""

    items: list[AdminUserItem]
    total: int
    limit: int
    offset: int


class UserPatch(BaseModel):
    """Cuerpo de ``PATCH /admin/users/{id}``: editar rol, estado o ambos."""

    model_config = ConfigDict(extra="forbid")

    role: UserRole | None = None
    status: UserStatus | None = None

    @model_validator(mode="after")
    def _al_menos_un_campo(self) -> "UserPatch":
        """Exige al menos un campo y que ninguno llegue como ``null``.

        Returns:
            La instancia validada.

        Raises:
            ValueError: Si no se envía ningún campo o alguno es ``null``.
        """
        if not self.model_fields_set:
            raise ValueError("Envía al menos un campo para modificar.")
        for campo in self.model_fields_set:
            if getattr(self, campo) is None:
                raise ValueError(f"El campo {campo} no puede ser null.")
        return self


def _aad_usuario(user_id: uuid.UUID, columna: str) -> str:
    """Devuelve el AAD con el que se cifró una columna de ``users``.

    Args:
        user_id: Id del usuario.
        columna: Nombre de la columna cifrada (p. ej. ``email_ct``).

    Returns:
        Cadena ``users.<columna>.<id>``.
    """
    return f"users.{columna}.{user_id}"


def _item_usuario(usuario: User) -> AdminUserItem:
    """Construye el usuario de la respuesta descifrando sus datos personales.

    Si una columna no se puede descifrar, la fila sale con valores por defecto y se
    registra solo el id del usuario, para que un dato dañado no tumbe el listado.

    Args:
        usuario: Fila de ``users`` sin ``password_hash`` cargado.

    Returns:
        El usuario con el correo y el nombre en claro y el código enmascarado.
    """
    try:
        correo = pii.revelar(usuario.email_ct, "", aad=_aad_usuario(usuario.id, "email_ct"))
        nombre, codigo = sesiones.datos_estudiante(usuario)
    except pii.PiiError:
        logger.warning(
            "admin.users: no se pudo descifrar un usuario",
            extra={"datos": {"evento": "admin.users.pii_error", "user_id": str(usuario.id)}},
        )
        correo = ""
        nombre, codigo = sesiones.datos_estudiante(None)
    return AdminUserItem(
        id=usuario.id,
        email=correo,
        full_name=nombre,
        student_code_masked=codigo,
        role=usuario.role,
        status=usuario.status,
        created_at=usuario.created_at,
    )


@router.get("/users", response_model=AdminUsersPage)
async def listar_usuarios(
    email: str | None = Query(default=None, max_length=254),
    student_code: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(obtener_base_datos),
) -> AdminUsersPage:
    """Lista usuarios; busca por correo o código exactos con el índice ciego (HU-26).

    Args:
        email: Correo exacto (se recorta y pasa a minúsculas, como en el registro).
        student_code: Código de estudiante exacto.
        limit: Máximo de usuarios por página (1 a 100).
        offset: Usuarios que se saltan.
        db: Sesión de base de datos.

    Returns:
        La página de usuarios, del más reciente al más antiguo, con el total.
    """
    condiciones: list[Any] = []
    if email is not None:
        condiciones.append(User.email_bidx == pii.indice_ciego(email.strip().lower()))
    if student_code is not None:
        condiciones.append(User.student_code_bidx == pii.indice_ciego(student_code.strip()))

    total = (
        await db.execute(select(func.count()).select_from(User).where(*condiciones))
    ).scalar_one()
    filas = (
        await db.scalars(
            select(User)
            # ST-SEC-03: svc_admin no puede leer password_hash (SRS §12.8)
            .options(defer(User.password_hash, raiseload=True))
            .where(*condiciones)
            .order_by(User.created_at.desc(), User.id.desc())
            .limit(limit)
            .offset(offset)
        )
    ).all()
    return AdminUsersPage(
        items=[_item_usuario(u) for u in filas], total=total, limit=limit, offset=offset
    )


@router.patch("/users/{user_id}", response_model=AdminUserItem)
async def editar_usuario(
    user_id: uuid.UUID,
    body: UserPatch,
    admin: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(obtener_base_datos),
) -> AdminUserItem:
    """Edita el rol o el estado de un usuario (HU-26, RF-ADM-08).

    Bloquear (``status=blocked``) hace lo mismo que ``admin_cli block-user``: revoca
    todos los refresh tokens y cierra la sesión de acceso abierta con ``admin_forced``,
    auditada como ``session_ended`` (RN-12, RF-ADM-09). Bloquear una cuenta ya
    bloqueada vuelve a cortar lo que haya quedado abierto. Un administrador no puede
    quitarse el rol, bloquearse ni dejarse pendiente de verificación.

    Args:
        user_id: Id del usuario a editar.
        body: Campos a modificar.
        admin: Administrador autenticado.
        db: Sesión de base de datos.

    Returns:
        El usuario actualizado.

    Raises:
        AppError: ``NOT_FOUND`` si el usuario no existe.
        AppError: ``CONFLICT`` si el administrador intenta cambiarse a sí mismo.
    """
    usuario = await db.scalar(
        select(User)
        .options(defer(User.password_hash, raiseload=True))
        .where(User.id == user_id)
        .with_for_update()
    )
    if usuario is None:
        raise AppError(ErrorCode.NOT_FOUND, detail="El usuario no existe.")

    if usuario.id == admin.id and (
        (body.role is not None and body.role != UserRole.admin)
        or (body.status is not None and body.status != UserStatus.active)
    ):
        raise AppError(
            ErrorCode.CONFLICT, detail="No puedes quitarte el rol ni desactivar tu propia cuenta."
        )

    if body.role is not None:
        usuario.role = body.role
    if body.status is not None:
        usuario.status = body.status

    metadatos: dict[str, Any] = {"fields": sorted(body.model_fields_set)}
    if body.status == UserStatus.blocked:
        refresh_revocados, sesion_cerrada = await usuarios.cortar_acceso(
            db,
            usuario.id,
            ahora=challenges.ahora(),
            actor_type=AuditActorType.user,
            actor_id=admin.id,
        )
        metadatos |= {
            "refresh_revocados": refresh_revocados,
            "sesion_cerrada": sesion_cerrada is not None,
        }

    await audit(
        db,
        actor_type=AuditActorType.user,
        actor_id=admin.id,
        action="user_updated",
        target_type="user",
        target_id=usuario.id,
        metadata_info=metadatos,
    )
    await db.commit()
    return _item_usuario(usuario)
