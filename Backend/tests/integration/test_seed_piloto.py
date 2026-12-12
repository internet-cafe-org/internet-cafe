"""Semilla del piloto contra PostgreSQL real (QA-02b)."""

import secrets

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.crypto import compute_blind_index, sha256_digest
from app.models import (
    AuditLog,
    EnrollmentCode,
    Lab,
    Machine,
    MachineMode,
    MachineStatus,
    User,
    UserRole,
    UserStatus,
)
from app.services.passwords import verify_password
from tools import seed_piloto
from tools.seed_piloto import EquipoPiloto, SalaPiloto, sembrar_piloto

CLAVE_BIDX = secrets.token_hex(32)
EMAIL = "admin.piloto@universidad.test"

SALAS = [
    SalaPiloto(
        "Sala Piloto 1",
        "Bloque A",
        (EquipoPiloto("PC-A", "passive"), EquipoPiloto("PC-B", "passive"), EquipoPiloto("PC-C", "kiosk")),
    )
]


async def _sembrar(
    sesiones: async_sessionmaker, password: str, salas=SALAS, generar_codigos: bool = False
):
    async with sesiones() as db:
        resumen = await sembrar_piloto(
            db,
            salas=salas,
            admin_email=EMAIL,
            admin_password=password,
            blind_index_key=CLAVE_BIDX,
            generar_codigos=generar_codigos,
        )
        await db.commit()
    return resumen


async def _contar(sesiones: async_sessionmaker, modelo) -> int:
    async with sesiones() as db:
        return await db.scalar(select(func.count()).select_from(modelo))


async def test_crea_admin_salas_y_equipos_con_su_modo(sesiones: async_sessionmaker) -> None:
    resumen = await _sembrar(sesiones, "contrasena-uno")

    assert resumen.admin_creado
    assert (resumen.salas_creadas, resumen.equipos_creados) == (1, 3)
    async with sesiones() as db:
        admin = await db.scalar(
            select(User).where(User.email_bidx == compute_blind_index(EMAIL, CLAVE_BIDX))
        )
        lab = await db.scalar(select(Lab))
        maquinas = {m.code: m for m in (await db.scalars(select(Machine))).all()}
    assert admin.role == UserRole.admin
    assert admin.status == UserStatus.active
    assert verify_password("contrasena-uno", admin.password_hash)
    assert (lab.name, lab.building) == ("Sala Piloto 1", "Bloque A")
    assert {c: m.mode for c, m in maquinas.items()} == {
        "PC-A": MachineMode.passive,
        "PC-B": MachineMode.passive,
        "PC-C": MachineMode.kiosk,
    }
    assert all(m.lab_id == lab.id for m in maquinas.values())
    assert all(m.status == MachineStatus.pending_enrollment for m in maquinas.values())


async def test_es_idempotente(sesiones: async_sessionmaker) -> None:
    await _sembrar(sesiones, "contrasena-uno")
    resumen = await _sembrar(sesiones, "contrasena-dos")

    assert not resumen.admin_creado
    assert (resumen.salas_creadas, resumen.equipos_creados, resumen.equipos_actualizados) == (0, 0, 0)
    assert await _contar(sesiones, User) == 1
    assert await _contar(sesiones, Lab) == 1
    assert await _contar(sesiones, Machine) == 3
    async with sesiones() as db:
        admin = await db.scalar(select(User))
    assert verify_password("contrasena-dos", admin.password_hash)


async def test_corrige_sala_y_modo_de_un_equipo_pendiente(sesiones: async_sessionmaker) -> None:
    await _sembrar(sesiones, "contrasena-uno")
    cambiadas = [
        SalaPiloto("Sala Piloto 2", None, (EquipoPiloto("PC-A", "kiosk"), EquipoPiloto("PC-B", "passive"))),
    ]
    resumen = await _sembrar(sesiones, "contrasena-uno", salas=cambiadas)

    # PC-A cambia de sala y de modo; PC-B solo de sala: dos equipos actualizados
    assert (resumen.salas_creadas, resumen.equipos_creados, resumen.equipos_actualizados) == (1, 0, 2)
    async with sesiones() as db:
        lab2 = await db.scalar(select(Lab).where(Lab.name == "Sala Piloto 2"))
        pc_a = await db.scalar(select(Machine).where(Machine.code == "PC-A"))
        pc_b = await db.scalar(select(Machine).where(Machine.code == "PC-B"))
    assert (pc_a.lab_id, pc_a.mode) == (lab2.id, MachineMode.kiosk)
    assert pc_b.lab_id == lab2.id  # ya estaba en passive; solo cambió de sala


async def test_un_equipo_ya_enrolado_no_se_toca(sesiones: async_sessionmaker) -> None:
    await _sembrar(sesiones, "contrasena-uno")
    async with sesiones() as db:
        pc_c = await db.scalar(select(Machine).where(Machine.code == "PC-C"))
        lab_original = pc_c.lab_id
        pc_c.status = MachineStatus.active
        await db.commit()

    cambiadas = [SalaPiloto("Otra sala", None, (EquipoPiloto("PC-C", "passive"),))]
    resumen = await _sembrar(sesiones, "contrasena-uno", salas=cambiadas)

    assert resumen.equipos_enrolados == 1
    assert resumen.equipos_actualizados == 0
    async with sesiones() as db:
        pc_c = await db.scalar(select(Machine).where(Machine.code == "PC-C"))
    assert (pc_c.lab_id, pc_c.mode, pc_c.status) == (lab_original, MachineMode.kiosk, MachineStatus.active)


async def test_codigos_solo_como_hash_y_uno_por_equipo(sesiones: async_sessionmaker) -> None:
    resumen = await _sembrar(sesiones, "contrasena-uno", generar_codigos=True)

    assert sorted(equipo for equipo, _ in resumen.codigos) == ["PC-A", "PC-B", "PC-C"]
    async with sesiones() as db:
        hashes = set((await db.scalars(select(EnrollmentCode.code_hash))).all())
    assert hashes == {sha256_digest(codigo) for _, codigo in resumen.codigos}


async def test_no_crea_nada_de_dev_y_audita_sin_secretos(sesiones: async_sessionmaker) -> None:
    resumen = await _sembrar(sesiones, "contrasena-uno", generar_codigos=True)

    async with sesiones() as db:
        nombres = (await db.scalars(select(Lab.name))).all()
        entrada = await db.scalar(select(AuditLog).where(AuditLog.action == "seed.piloto"))
    assert nombres == ["Sala Piloto 1"]  # ninguna "Sala Dev N"
    assert entrada.metadata_info["codigos"] == 3
    texto = str(entrada.metadata_info)
    assert "contrasena-uno" not in texto
    assert resumen.codigos[0][1] not in texto

async def _vigentes_por_equipo(sesiones: async_sessionmaker) -> dict[str, int]:
    async with sesiones() as db:
        filas = (
            await db.execute(
                select(Machine.code, func.count(EnrollmentCode.id))
                .outerjoin(
                    EnrollmentCode,
                    (EnrollmentCode.machine_id == Machine.id) & EnrollmentCode.used_at.is_(None),
                )
                .group_by(Machine.code)
            )
        ).all()
    return dict(filas)


async def test_repetir_deja_un_solo_codigo_vigente_por_equipo(sesiones: async_sessionmaker) -> None:
    # Hallazgo 1 de la revisión del PR #361: antes quedaban 2, 2 y 0
    primera = await _sembrar(sesiones, "contrasena-uno", generar_codigos=True)
    segunda = await _sembrar(sesiones, "contrasena-uno", generar_codigos=True)

    assert await _vigentes_por_equipo(sesiones) == {"PC-A": 1, "PC-B": 1, "PC-C": 1}
    assert primera.codigos_invalidados == 0
    assert segunda.codigos_invalidados == 3
    async with sesiones() as db:
        vigentes = set(
            (await db.scalars(select(EnrollmentCode.code_hash).where(EnrollmentCode.used_at.is_(None)))).all()
        )
    # Los vigentes son justo los del último archivo de códigos
    assert vigentes == {sha256_digest(codigo) for _, codigo in segunda.codigos}


async def test_todo_equipo_pendiente_recibe_exactamente_un_codigo(sesiones: async_sessionmaker) -> None:
    # Hallazgo 2: ningún equipo pendiente se queda sin código y ninguno recibe dos
    resumen = await _sembrar(sesiones, "contrasena-uno", generar_codigos=True)

    assert sorted(equipo for equipo, _ in resumen.codigos) == ["PC-A", "PC-B", "PC-C"]
    assert await _vigentes_por_equipo(sesiones) == {"PC-A": 1, "PC-B": 1, "PC-C": 1}


async def test_un_equipo_enrolado_no_recibe_codigo(sesiones: async_sessionmaker) -> None:
    await _sembrar(sesiones, "contrasena-uno")
    async with sesiones() as db:
        pc_c = await db.scalar(select(Machine).where(Machine.code == "PC-C"))
        pc_c.status = MachineStatus.active
        await db.commit()

    resumen = await _sembrar(sesiones, "contrasena-uno", generar_codigos=True)

    assert sorted(equipo for equipo, _ in resumen.codigos) == ["PC-A", "PC-B"]


async def test_sin_generar_codigos_no_toca_los_vigentes(sesiones: async_sessionmaker) -> None:
    await _sembrar(sesiones, "contrasena-uno", generar_codigos=True)
    resumen = await _sembrar(sesiones, "contrasena-uno")

    assert resumen.codigos == [] and resumen.codigos_invalidados == 0
    assert await _vigentes_por_equipo(sesiones) == {"PC-A": 1, "PC-B": 1, "PC-C": 1}


async def test_rechaza_mas_equipos_pendientes_que_el_maximo(
    sesiones: async_sessionmaker, monkeypatch
) -> None:
    monkeypatch.setattr(seed_piloto, "MAX_CODIGOS", 2)
    with pytest.raises(ValueError, match="máximo"):
        await _sembrar(sesiones, "contrasena-uno", generar_codigos=True)
    assert await _contar(sesiones, EnrollmentCode) == 0
