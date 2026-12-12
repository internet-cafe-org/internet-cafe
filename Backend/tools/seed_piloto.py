"""Semilla idempotente del piloto (QA-02b): administrador, salas y equipos reales.

Complementa a ``tools.seed_dev`` (QA-02a). Aquí no hay nombres inventados: las salas y los
equipos salen de un archivo JSON con los datos reales del piloto (PEND-07); la plantilla
está en ``tools/datos/piloto.ejemplo.json``. Volver a correrla no duplica nada: el administrador se
busca por su índice ciego, las salas por nombre y los equipos por código. Un equipo que ya
se enroló no se toca.

Con --generar-codigos cada equipo pendiente recibe exactamente UN código nuevo, y sus códigos
anteriores sin usar se invalidan (``used_at``), igual que BE-13
(``POST /admin/machines/{id}/enrollment-code``). Así, después de cualquier número de corridas,
cada equipo pendiente tiene un solo código vigente: el del último archivo de códigos.

Corre con APP_ENV=dev (ensayo) o APP_ENV=prod (piloto real). Lee del entorno:
    DATABASE_URL          conexión a la base
    BLIND_INDEX_KEY       la misma clave que usa la API de ese entorno
    DATA_ENC_KEYS         el mismo anillo de llaves que usa la API (cifra el correo del admin)
    SEED_ADMIN_EMAIL      correo del administrador (obligatorio, sin valor por defecto)
    SEED_ADMIN_PASSWORD   contraseña del administrador (política de 10 a 128)

La contraseña y los códigos NUNCA se imprimen. Los códigos en claro solo se escriben en el
archivo de --salida-codigos; en la base queda su SHA-256.

Formato del archivo de datos (``tools/datos/piloto.ejemplo.json`` es la plantilla):

    {"salas": [{"nombre": "...", "edificio": "...",
                "equipos": [{"codigo": "PC-A", "modo": "pasivo"}]}]}

    python -m tools.seed_piloto --datos piloto.json --solo-validar
    python -m tools.seed_piloto --datos piloto.json --generar-codigos --salida-codigos codigos.txt
"""

import argparse
import asyncio
import json
import os
import re
import sys
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

# Igual que tools.seed_dev.MAX_CODIGOS (una prueba lo vigila). No se importa seed_dev aquí para
# que --solo-validar funcione sin SQLAlchemy: esas librerías se cargan solo al tocar la base.
# Con un código por equipo pendiente, es el máximo de equipos pendientes al generar códigos.
MAX_CODIGOS = 50
ENTORNOS_PERMITIDOS = ("dev", "prod")
ADMIN_NOMBRE = "Administrador del piloto"
MARCA_PLANTILLA = "reemplazar"
PATRON_CODIGO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
MODOS = {"pasivo": "passive", "passive": "passive", "kiosco": "kiosk", "kiosk": "kiosk"}


@dataclass(frozen=True)
class EquipoPiloto:
    """Un equipo del piloto: su código y su modo (``passive`` o ``kiosk``)."""

    codigo: str
    modo: str


@dataclass(frozen=True)
class SalaPiloto:
    """Una sala del piloto con sus equipos."""

    nombre: str
    edificio: str | None
    equipos: tuple[EquipoPiloto, ...]


@dataclass
class ResumenPiloto:
    """Lo que creó o encontró la semilla del piloto."""

    admin_creado: bool
    salas_creadas: int
    equipos_creados: int
    equipos_actualizados: int
    equipos_enrolados: int  # ya enrolados: se dejan intactos
    codigos: list[tuple[str, str]]  # (código del equipo, código de enrolamiento en claro)
    codigos_invalidados: int = 0  # códigos anteriores sin usar que se marcaron con used_at


def _texto(valor: object, campo: str, maximo: int, *, obligatorio: bool = True) -> str | None:
    if valor is None and not obligatorio:
        return None
    if not isinstance(valor, str) or (obligatorio and not valor.strip()):
        raise ValueError(f"{campo} debe ser un texto no vacío.")
    valor = valor.strip()
    if len(valor) > maximo:
        raise ValueError(f"{campo} supera {maximo} caracteres.")
    if MARCA_PLANTILLA in valor.lower():
        raise ValueError(f"{campo} todavía tiene el texto de la plantilla ('{valor}').")
    return valor or None


def validar_datos(crudo: object) -> list[SalaPiloto]:
    """Valida el contenido del JSON de datos del piloto.

    Args:
        crudo: Lo que devolvió ``json.load``.

    Returns:
        Las salas del piloto, ya normalizadas.

    Raises:
        ValueError: Si falta algo, hay duplicados o queda texto de la plantilla.
    """
    if not isinstance(crudo, dict) or not isinstance(crudo.get("salas"), list) or not crudo["salas"]:
        raise ValueError("El archivo debe tener una lista 'salas' con al menos una sala.")
    salas: list[SalaPiloto] = []
    nombres: set[str] = set()
    codigos: set[str] = set()
    for i, sala in enumerate(crudo["salas"], start=1):
        if not isinstance(sala, dict):
            raise ValueError(f"La sala {i} debe ser un objeto.")
        nombre = _texto(sala.get("nombre"), f"salas[{i}].nombre", 80)
        edificio = _texto(sala.get("edificio"), f"salas[{i}].edificio", 80, obligatorio=False)
        if nombre in nombres:
            raise ValueError(f"La sala '{nombre}' está repetida.")
        nombres.add(nombre)
        if not isinstance(sala.get("equipos"), list) or not sala["equipos"]:
            raise ValueError(f"La sala '{nombre}' necesita al menos un equipo.")
        equipos: list[EquipoPiloto] = []
        for j, equipo in enumerate(sala["equipos"], start=1):
            if not isinstance(equipo, dict):
                raise ValueError(f"El equipo {j} de '{nombre}' debe ser un objeto.")
            codigo = _texto(equipo.get("codigo"), f"'{nombre}'.equipos[{j}].codigo", 40)
            if not PATRON_CODIGO.match(codigo):
                raise ValueError(f"El código '{codigo}' solo admite letras, números, '.', '_' y '-'.")
            if codigo in codigos:
                raise ValueError(f"El código de equipo '{codigo}' está repetido.")
            codigos.add(codigo)
            modo = MODOS.get(str(equipo.get("modo", "")).strip().lower())
            if modo is None:
                raise ValueError(f"El modo de '{codigo}' debe ser 'pasivo' o 'kiosco'.")
            equipos.append(EquipoPiloto(codigo, modo))
        salas.append(SalaPiloto(nombre, edificio, tuple(equipos)))
    return salas


def cargar_datos(ruta: Path) -> list[SalaPiloto]:
    """Lee y valida el archivo JSON de datos del piloto.

    Args:
        ruta: Ruta del archivo.

    Returns:
        Las salas del piloto.

    Raises:
        ValueError: Si no se puede leer, no es JSON o no pasa la validación.
    """
    try:
        crudo = json.loads(ruta.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"No se pudo leer {ruta}: {exc.strerror}.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"{ruta} no es un JSON válido: {exc.msg} (línea {exc.lineno}).") from exc
    return validar_datos(crudo)


def validar_entorno(app_env: str) -> None:
    """Impide correr la semilla del piloto fuera de dev o prod.

    Args:
        app_env: Valor de ``APP_ENV``.

    Raises:
        ValueError: Si el entorno no es ``dev`` ni ``prod``.
    """
    if app_env not in ENTORNOS_PERMITIDOS:
        raise ValueError("La semilla del piloto solo corre con APP_ENV=dev o APP_ENV=prod.")


def validar_admin_email(correo: str | None) -> str:
    """Exige un correo real para el administrador (sin valor por defecto).

    Args:
        correo: Valor de ``SEED_ADMIN_EMAIL``.

    Returns:
        El correo normalizado.

    Raises:
        ValueError: Si falta, no parece un correo o es de un dominio ``.invalid``.
    """
    correo = (correo or "").strip().lower()
    if not correo:
        raise ValueError("define SEED_ADMIN_EMAIL con el correo del administrador.")
    if correo.count("@") != 1 or correo.startswith("@") or correo.endswith("@"):
        raise ValueError("SEED_ADMIN_EMAIL no parece un correo.")
    if correo.endswith(".invalid"):
        raise ValueError("SEED_ADMIN_EMAIL no puede ser un correo de ejemplo (.invalid).")
    return correo


async def sembrar_piloto(
    db: "AsyncSession",
    *,
    salas: list[SalaPiloto],
    admin_email: str,
    admin_password: str,
    blind_index_key: str,
    generar_codigos: bool = False,
    vigencia_horas: int = 24,
) -> ResumenPiloto:
    """Deja la base con los datos del piloto. No hace commit: lo decide quien llama.

    Args:
        db: Sesión de base de datos.
        salas: Salas y equipos del piloto, ya validados.
        admin_email: Correo del administrador.
        admin_password: Contraseña del administrador.
        blind_index_key: Clave del índice ciego del correo.
        generar_codigos: Si es ``True``, cada equipo pendiente recibe un código nuevo y sus
            códigos anteriores sin usar se invalidan (como BE-13).
        vigencia_horas: Vigencia de los códigos.

    Returns:
        Lo que se creó, lo que se actualizó y los códigos en claro.

    Raises:
        ValueError: Si se piden códigos y no hay equipos por enrolar o hay más de ``MAX_CODIGOS``.
    """
    # Importaciones locales: app.config exige variables de entorno al importarse
    from sqlalchemy import select, update

    from app.audit import audit
    from app.crypto import compute_blind_index, sha256_digest
    from app.models import (
        AuditActorType,
        EnrollmentCode,
        Lab,
        Machine,
        MachineMode,
        MachineStatus,
        User,
        UserRole,
        UserStatus,
    )
    from app.services import pii
    from app.services.passwords import hash_password
    from tools.seed_dev import generar_codigo_enrolamiento

    ahora = datetime.now(UTC)

    # Administrador: se busca por índice ciego; si existe, se reafirma rol, estado y contraseña.
    email_bidx = compute_blind_index(admin_email, blind_index_key)
    admin = await db.scalar(select(User).where(User.email_bidx == email_bidx))
    admin_creado = admin is None
    if admin is None:
        uid = uuid.uuid4()
        admin = User(
            id=uid,
            email_ct=pii.proteger(admin_email, aad=f"users.email_ct.{uid}"),
            email_bidx=email_bidx,
            full_name_ct=pii.proteger(ADMIN_NOMBRE, aad=f"users.full_name_ct.{uid}"),
            privacy_consent_at=ahora,
        )
        db.add(admin)
    admin.password_hash = hash_password(admin_password)
    admin.role = UserRole.admin
    admin.status = UserStatus.active
    admin.email_verified_at = admin.email_verified_at or ahora
    await db.flush()

    salas_creadas = equipos_creados = equipos_actualizados = equipos_enrolados = 0
    pendientes: list[Machine] = []
    for sala in salas:
        lab = await db.scalar(select(Lab).where(Lab.name == sala.nombre))
        if lab is None:
            lab = Lab(name=sala.nombre, building=sala.edificio)
            db.add(lab)
            await db.flush()
            salas_creadas += 1
        elif lab.building != sala.edificio:
            lab.building = sala.edificio
        for equipo in sala.equipos:
            modo = MachineMode(equipo.modo)
            # FOR UPDATE: el equipo queda bloqueado hasta el commit, así no se cruza con un
            # enrolamiento ni con BE-13 mientras se invalidan y se crean sus códigos.
            maquina = (
                await db.execute(
                    select(Machine)
                    .where(Machine.code == equipo.codigo)
                    .with_for_update()
                    .execution_options(populate_existing=True)
                )
            ).scalar_one_or_none()
            if maquina is None:
                maquina = Machine(code=equipo.codigo, lab_id=lab.id, mode=modo)
                db.add(maquina)
                await db.flush()
                equipos_creados += 1
            elif maquina.status != MachineStatus.pending_enrollment:
                equipos_enrolados += 1  # ya enrolado: no se le cambia la sala ni el modo
                continue
            elif maquina.lab_id != lab.id or maquina.mode != modo:
                maquina.lab_id = lab.id
                maquina.mode = modo
                equipos_actualizados += 1
            pendientes.append(maquina)

    generados: list[tuple[str, str]] = []
    codigos_invalidados = 0
    if generar_codigos:
        if not pendientes:
            raise ValueError("No hay equipos pendientes de enrolar para asignar códigos.")
        if len(pendientes) > MAX_CODIGOS:
            raise ValueError(
                f"Hay {len(pendientes)} equipos pendientes y el máximo por corrida es {MAX_CODIGOS}."
            )
        for maquina in pendientes:
            # Un solo código vigente por equipo: los anteriores sin usar quedan invalidados
            invalidados = await db.execute(
                update(EnrollmentCode)
                .where(EnrollmentCode.machine_id == maquina.id, EnrollmentCode.used_at.is_(None))
                .values(used_at=ahora)
                .execution_options(synchronize_session=False)
            )
            codigos_invalidados += invalidados.rowcount or 0
            codigo = generar_codigo_enrolamiento()
            db.add(
                EnrollmentCode(
                    machine_id=maquina.id,
                    code_hash=sha256_digest(codigo),
                    created_by=admin.id,
                    expires_at=ahora + timedelta(hours=vigencia_horas),
                )
            )
            generados.append((maquina.code, codigo))

    await audit(
        db,
        AuditActorType.system,
        "seed.piloto",
        metadata_info={
            "admin_creado": admin_creado,
            "salas_creadas": salas_creadas,
            "equipos_creados": equipos_creados,
            "equipos_actualizados": equipos_actualizados,
            "equipos_enrolados": equipos_enrolados,
            "codigos": len(generados),
            "codigos_invalidados": codigos_invalidados,
        },
    )
    await db.flush()
    return ResumenPiloto(
        admin_creado,
        salas_creadas,
        equipos_creados,
        equipos_actualizados,
        equipos_enrolados,
        generados,
        codigos_invalidados,
    )


async def _ejecutar(
    args: argparse.Namespace, salas: list[SalaPiloto], admin_email: str, admin_password: str
) -> ResumenPiloto:
    from app.config import settings
    from app.database import SesionLocalAsync, motor_async

    if not settings.blind_index_key:
        raise ValueError("Define BLIND_INDEX_KEY (la misma de la API de este entorno).")
    try:
        async with SesionLocalAsync() as db:
            resumen = await sembrar_piloto(
                db,
                salas=salas,
                admin_email=admin_email,
                admin_password=admin_password,
                blind_index_key=settings.blind_index_key,
                generar_codigos=args.generar_codigos,
                vigencia_horas=args.vigencia_horas,
            )
            await db.commit()
    finally:
        await motor_async.dispose()
    return resumen


def _info(mensaje: str) -> None:
    sys.stdout.write(f"{mensaje}\n")


def _error(mensaje: str) -> None:
    sys.stderr.write(f"ERROR: {mensaje}\n")


def _escribir_codigos(ruta: Path, codigos: list[tuple[str, str]]) -> None:
    lineas = "\n".join(f"{equipo}\t{codigo}" for equipo, codigo in codigos) + "\n"
    # Permisos 600 desde la creación: el archivo trae secretos en claro
    descriptor = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as archivo:
        archivo.write(lineas)


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de la línea de comandos.

    Args:
        argv: Argumentos; por defecto, los del proceso.

    Returns:
        Código de salida del proceso.
    """
    parser = argparse.ArgumentParser(description="Semilla idempotente del piloto (QA-02b).")
    parser.add_argument("--datos", type=Path, required=True, help="JSON con las salas y los equipos.")
    parser.add_argument(
        "--solo-validar", action="store_true", help="Valida el archivo y termina, sin tocar la base."
    )
    parser.add_argument(
        "--generar-codigos",
        action="store_true",
        help="Un código nuevo por equipo pendiente; invalida los anteriores sin usar (como BE-13).",
    )
    parser.add_argument("--vigencia-horas", type=int, default=24)
    parser.add_argument(
        "--salida-codigos", type=Path, help="Archivo donde escribir los códigos en claro."
    )
    args = parser.parse_args(argv)

    if args.solo_validar:
        try:
            salas = cargar_datos(args.datos)
        except ValueError as exc:
            _error(str(exc))
            return 1
        _info(f"Archivo válido: {len(salas)} salas y {sum(len(s.equipos) for s in salas)} equipos.")
        return 0

    try:
        validar_entorno(os.environ.get("APP_ENV", ""))
    except ValueError as exc:
        _error(str(exc))
        return 2
    admin_password = os.environ.get("SEED_ADMIN_PASSWORD")
    if not admin_password:
        _error("define SEED_ADMIN_PASSWORD en el entorno.")
        return 2
    try:
        admin_email = validar_admin_email(os.environ.get("SEED_ADMIN_EMAIL"))
    except ValueError as exc:
        _error(str(exc))
        return 2
    if args.generar_codigos and not args.salida_codigos:
        _error("con --generar-codigos hay que indicar --salida-codigos.")
        return 2

    try:
        salas = cargar_datos(args.datos)
        resumen = asyncio.run(_ejecutar(args, salas, admin_email, admin_password))
    except ValueError as exc:
        _error(str(exc))
        return 1

    if resumen.codigos:
        _escribir_codigos(args.salida_codigos, resumen.codigos)
    _info(
        f"Semilla del piloto aplicada: administrador {'creado' if resumen.admin_creado else 'actualizado'}, "
        f"{resumen.salas_creadas} salas nuevas, {resumen.equipos_creados} equipos nuevos, "
        f"{resumen.equipos_actualizados} equipos actualizados, {resumen.equipos_enrolados} ya enrolados "
        f"(sin cambios), {len(resumen.codigos)} códigos de enrolamiento "
        f"({resumen.codigos_invalidados} anteriores invalidados)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())