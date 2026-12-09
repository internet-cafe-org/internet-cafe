# -*- coding: utf-8 -*-
import uuid as _uuid
import pytest
import httpx
from fastapi import Depends, FastAPI
from app.database import obtener_base_datos
from types import SimpleNamespace
from app.models import Machine, MachineStatus, UserRole, UserStatus
from app.security.dependencies import require_admin, require_machine, require_user
from tests.firmador import firma_de, firmador_de

@pytest.fixture
def jwt_keys(monkeypatch):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from app.config import settings
    clave = ec.generate_private_key(ec.SECP256R1())
    privada = clave.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    publica = clave.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    monkeypatch.setattr(settings, 'jwt_private_key', privada)
    monkeypatch.setattr(settings, 'jwt_public_key', publica)

def _crear_actor(role: str) -> dict:
    from app.jwt import create_access_token
    actor_id = _uuid.uuid4()
    token = create_access_token(subject=str(actor_id), role=role)
    return {'id': actor_id, 'token': token, 'headers': {'Authorization': f'Bearer {token}'}}

@pytest.fixture
def student(jwt_keys): return _crear_actor('student')

@pytest.fixture
def admin(jwt_keys): return _crear_actor('admin')

@pytest.fixture
def equipo():
    machine = Machine(id=_uuid.uuid4(), code='LAB-TEST-01', status=MachineStatus.active, **firmador_de('LAB-TEST-01').clave_enrolada)
    return {'machine': machine, 'firma': firma_de(machine.code)}

class _Resultado:
    def __init__(self, valor, cuenta=None): self._valor, self._cuenta = valor, cuenta
    def scalar_one_or_none(self): return self._valor
    def one_or_none(self): return self._cuenta

class _BaseFalsa:
    def __init__(self, machine, cuenta): self._machine, self._cuenta = machine, cuenta
    async def execute(self, _consulta): return _Resultado(self._machine, self._cuenta)

def _cuenta(role: str, status: UserStatus = UserStatus.active):
    """Fila (role, status) que require_user lee de la base."""
    return SimpleNamespace(role=UserRole(role), status=status)

_SIN_CUENTA = object()

def _crear_app(machine=None, cuenta=_SIN_CUENTA, role: str = 'student') -> FastAPI:
    if cuenta is _SIN_CUENTA:
        cuenta = _cuenta(role)
    app = FastAPI()
    @app.get('/usuario')
    async def usuario(u=Depends(require_user)): return {'id': str(u.id), 'role': u.role.value}
    @app.get('/admin')
    async def solo_admin(u=Depends(require_admin)): return {'id': str(u.id)}
    @app.get('/equipo')
    async def equipo(m=Depends(require_machine)): return {'code': m.code}
    app.dependency_overrides[obtener_base_datos] = lambda: _BaseFalsa(machine, cuenta)
    return app

def _cliente(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test')

@pytest.mark.asyncio
async def test_require_user_camino_feliz(student):
    async with _cliente(_crear_app()) as c: r = await c.get('/usuario', headers=student['headers'])
    assert r.status_code == 200

@pytest.mark.asyncio
async def test_require_user_sin_token_da_401(jwt_keys):
    async with _cliente(_crear_app()) as c: r = await c.get('/usuario')
    assert r.status_code == 401

@pytest.mark.asyncio
async def test_require_user_token_basura_da_401(jwt_keys):
    async with _cliente(_crear_app()) as c: r = await c.get('/usuario', headers={'Authorization': 'Bearer basura'})
    assert r.status_code == 401

@pytest.mark.asyncio
async def test_require_admin_camino_feliz(admin):
    async with _cliente(_crear_app(role='admin')) as c: r = await c.get('/admin', headers=admin['headers'])
    assert r.status_code == 200

@pytest.mark.asyncio
async def test_require_admin_con_rol_estudiante_da_403(student):
    async with _cliente(_crear_app()) as c: r = await c.get('/admin', headers=student['headers'])
    assert r.status_code == 403

@pytest.mark.asyncio
async def test_require_machine_camino_feliz(equipo):
    async with _cliente(_crear_app(machine=equipo['machine'])) as c: r = await c.get('/equipo', auth=equipo['firma'])
    assert r.status_code == 200

@pytest.mark.asyncio
async def test_require_machine_con_token_da_401(equipo):
    cabeceras = {'X-Machine-Code': 'LAB-TEST-01', 'X-Machine-Key': 'token-ficticio'}
    async with _cliente(_crear_app(machine=equipo['machine'])) as c: r = await c.get('/equipo', headers=cabeceras)
    assert r.status_code == 401
    assert r.json()['detail']['code'] == 'MACHINE_SIGNATURE_INVALID'


@pytest.mark.asyncio
async def test_require_user_cuenta_inexistente_da_401(student):
    async with _cliente(_crear_app(cuenta=None)) as c: r = await c.get('/usuario', headers=student['headers'])
    assert r.status_code == 401
    assert r.json()['detail']['code'] == 'AUTH_INVALID_CREDENTIALS'

@pytest.mark.asyncio
@pytest.mark.parametrize('estado', [UserStatus.blocked, UserStatus.pending_verification])
async def test_require_user_cuenta_no_activa_da_403(student, estado):
    """Bloquear la cuenta corta el acceso aunque el token siga vigente (RN-09, RN-12)."""
    app = _crear_app(cuenta=_cuenta('student', estado))
    async with _cliente(app) as c: r = await c.get('/usuario', headers=student['headers'])
    assert r.status_code == 403
    assert r.json()['detail']['code'] == 'FORBIDDEN'

@pytest.mark.asyncio
async def test_require_admin_usa_el_rol_de_la_base_y_no_el_del_token(admin):
    """Un token emitido como admin no abre /admin si en la base ya es estudiante (RF-ADM-08)."""
    async with _cliente(_crear_app(role='student')) as c: r = await c.get('/admin', headers=admin['headers'])
    assert r.status_code == 403
