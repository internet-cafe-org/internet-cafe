"""Semilla del piloto (QA-02b): validación de datos y guardas, sin red ni base."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tools import seed_dev, seed_piloto

EJEMPLO = Path(seed_piloto.__file__).parent / "datos" / "piloto.ejemplo.json"
BACKEND = Path(seed_piloto.__file__).parents[1]


def test_el_maximo_de_codigos_coincide_con_la_semilla_de_dev() -> None:
    assert seed_piloto.MAX_CODIGOS == seed_dev.MAX_CODIGOS


def test_validar_el_archivo_no_necesita_sqlalchemy() -> None:
    # Un tester sin las dependencias del backend debe poder correr --solo-validar
    codigo = "import sys, tools.seed_piloto; sys.exit(1 if 'sqlalchemy' in sys.modules else 0)"
    resultado = subprocess.run([sys.executable, "-c", codigo], cwd=BACKEND, capture_output=True)
    assert resultado.returncode == 0, resultado.stderr.decode()


def _datos(**cambios) -> dict:
    sala = {
        "nombre": "Sala 101",
        "edificio": "Bloque A",
        "equipos": [
            {"codigo": "PC-A", "modo": "pasivo"},
            {"codigo": "PC-C", "modo": "kiosco"},
        ],
    }
    sala.update(cambios)
    return {"salas": [sala]}


def _archivo(tmp_path: Path, contenido: dict | str) -> Path:
    ruta = tmp_path / "piloto.json"
    ruta.write_text(
        contenido if isinstance(contenido, str) else json.dumps(contenido), encoding="utf-8"
    )
    return ruta


def test_datos_validos_se_normalizan() -> None:
    (sala,) = seed_piloto.validar_datos(_datos(nombre="  Sala 101  "))

    assert sala.nombre == "Sala 101"
    assert sala.edificio == "Bloque A"
    assert [(e.codigo, e.modo) for e in sala.equipos] == [("PC-A", "passive"), ("PC-C", "kiosk")]


def test_el_edificio_es_opcional() -> None:
    (sala,) = seed_piloto.validar_datos(_datos(edificio=None))
    assert sala.edificio is None


@pytest.mark.parametrize(
    ("crudo", "mensaje"),
    [
        ([], "lista 'salas'"),
        ({"salas": []}, "lista 'salas'"),
        (_datos(nombre=""), "nombre"),
        (_datos(nombre="x" * 81), "80 caracteres"),
        (_datos(equipos=[]), "al menos un equipo"),
        (_datos(equipos=[{"codigo": "PC A", "modo": "pasivo"}]), "solo admite"),
        (_datos(equipos=[{"codigo": "x" * 41, "modo": "pasivo"}]), "40 caracteres"),
        (_datos(equipos=[{"codigo": "PC-A", "modo": "otro"}]), "pasivo' o 'kiosco"),
        (_datos(equipos=[{"codigo": "PC-A"}]), "pasivo' o 'kiosco"),
        (
            _datos(equipos=[{"codigo": "PC-A", "modo": "pasivo"}, {"codigo": "PC-A", "modo": "kiosco"}]),
            "repetido",
        ),
        (_datos(nombre="REEMPLAZAR: sala real"), "plantilla"),
    ],
)
def test_datos_invalidos_se_rechazan(crudo, mensaje: str) -> None:
    with pytest.raises(ValueError, match=mensaje):
        seed_piloto.validar_datos(crudo)


def test_salas_repetidas_se_rechazan() -> None:
    crudo = {"salas": _datos()["salas"] * 2}
    with pytest.raises(ValueError, match="repetida"):
        seed_piloto.validar_datos(crudo)


def test_json_malformado_da_un_error_claro(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no es un JSON válido"):
        seed_piloto.cargar_datos(_archivo(tmp_path, "{ esto no es json"))


def test_archivo_inexistente_da_un_error_claro(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="No se pudo leer"):
        seed_piloto.cargar_datos(tmp_path / "no-existe.json")


def test_la_plantilla_no_se_puede_sembrar_sin_editarla() -> None:
    with pytest.raises(ValueError, match="plantilla"):
        seed_piloto.cargar_datos(EJEMPLO)


def test_la_plantilla_es_valida_una_vez_rellenada(tmp_path: Path) -> None:
    texto = EJEMPLO.read_text(encoding="utf-8").replace("REEMPLAZAR: ", "")
    salas = seed_piloto.cargar_datos(_archivo(tmp_path, texto))

    modos = {e.codigo: e.modo for e in salas[0].equipos}
    assert modos == {"PC-A": "passive", "PC-B": "passive", "PC-C": "kiosk"}  # plan de aceptación


@pytest.mark.parametrize("entorno", ["dev", "prod"])
def test_entornos_permitidos(entorno: str) -> None:
    seed_piloto.validar_entorno(entorno)


@pytest.mark.parametrize("entorno", ["test", "staging", ""])
def test_entornos_no_permitidos(entorno: str) -> None:
    with pytest.raises(ValueError, match="APP_ENV=dev o APP_ENV=prod"):
        seed_piloto.validar_entorno(entorno)


def test_correo_del_admin_se_normaliza() -> None:
    assert seed_piloto.validar_admin_email("  Admin@Universidad.edu.co ") == "admin@universidad.edu.co"


@pytest.mark.parametrize("correo", [None, "", "   ", "sin-arroba", "a@b@c", "@dominio.co", "admin@dev.invalid"])
def test_correo_del_admin_invalido(correo) -> None:
    with pytest.raises(ValueError, match="SEED_ADMIN_EMAIL"):
        seed_piloto.validar_admin_email(correo)


def _entorno(monkeypatch, **valores) -> None:
    base = {"APP_ENV": "prod", "SEED_ADMIN_PASSWORD": "contrasena-de-prueba", "SEED_ADMIN_EMAIL": "a@u.co"}
    base.update(valores)
    for nombre in ("APP_ENV", "SEED_ADMIN_PASSWORD", "SEED_ADMIN_EMAIL"):
        if base.get(nombre) is None:
            monkeypatch.delenv(nombre, raising=False)
        else:
            monkeypatch.setenv(nombre, base[nombre])


@pytest.mark.parametrize("entorno", ["test", ""])
def test_se_niega_fuera_de_dev_y_prod(entorno: str, tmp_path: Path, monkeypatch, capsys) -> None:
    _entorno(monkeypatch, APP_ENV=entorno)
    assert seed_piloto.main(["--datos", str(_archivo(tmp_path, _datos()))]) == 2
    assert "APP_ENV=dev o APP_ENV=prod" in capsys.readouterr().err


def test_exige_la_contrasena(tmp_path: Path, monkeypatch, capsys) -> None:
    _entorno(monkeypatch, SEED_ADMIN_PASSWORD=None)
    assert seed_piloto.main(["--datos", str(_archivo(tmp_path, _datos()))]) == 2
    assert "SEED_ADMIN_PASSWORD" in capsys.readouterr().err


@pytest.mark.parametrize("correo", [None, "admin@dev.invalid"])
def test_exige_un_correo_real_para_el_admin(correo, tmp_path: Path, monkeypatch, capsys) -> None:
    _entorno(monkeypatch, SEED_ADMIN_EMAIL=correo)
    assert seed_piloto.main(["--datos", str(_archivo(tmp_path, _datos()))]) == 2
    assert "SEED_ADMIN_EMAIL" in capsys.readouterr().err


def test_codigos_sin_archivo_de_salida_se_rechazan(tmp_path: Path, monkeypatch, capsys) -> None:
    _entorno(monkeypatch)
    assert seed_piloto.main(["--datos", str(_archivo(tmp_path, _datos())), "--generar-codigos"]) == 2
    assert "--salida-codigos" in capsys.readouterr().err


def test_solo_validar_no_necesita_entorno_ni_base(tmp_path: Path, monkeypatch, capsys) -> None:
    _entorno(monkeypatch, APP_ENV=None, SEED_ADMIN_PASSWORD=None, SEED_ADMIN_EMAIL=None)
    assert seed_piloto.main(["--datos", str(_archivo(tmp_path, _datos())), "--solo-validar"]) == 0
    assert "1 salas y 2 equipos" in capsys.readouterr().out


def test_solo_validar_falla_con_la_plantilla(monkeypatch, capsys) -> None:
    _entorno(monkeypatch, APP_ENV=None)
    assert seed_piloto.main(["--datos", str(EJEMPLO), "--solo-validar"]) == 1
    assert "plantilla" in capsys.readouterr().err

def test_ya_no_acepta_un_numero_de_codigos(tmp_path: Path) -> None:
    # El reparto es siempre un código por equipo pendiente: no hay --codigos N
    with pytest.raises(SystemExit):
        seed_piloto.main(["--datos", str(_archivo(tmp_path, _datos())), "--codigos", "2"])
