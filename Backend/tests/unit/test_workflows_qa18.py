"""Workflows manuales de prod y admin-cli (QA-18): sin red, sin base y sin GitHub."""

from pathlib import Path

import pytest
import yaml

from tools import reset_prod

CARPETA = Path(__file__).resolve().parents[3] / ".github" / "workflows"
NOMBRES = ("prod-seed", "prod-reset", "admin-cli")


def _texto(nombre: str) -> str:
    return (CARPETA / f"{nombre}.yml").read_text(encoding="utf-8")


def _flujo(nombre: str) -> dict:
    return yaml.safe_load(_texto(nombre))


def _disparadores(flujo: dict) -> dict:
    # PyYAML (YAML 1.1) lee la clave `on` como el booleano True
    return flujo["on"] if "on" in flujo else flujo[True]


def _comandos(job: dict) -> str:
    return "\n".join(paso.get("run", "") for paso in job["steps"])


@pytest.mark.parametrize("nombre", NOMBRES)
def test_solo_se_corren_a_mano_y_con_permisos_minimos(nombre: str) -> None:
    flujo = _flujo(nombre)

    assert set(_disparadores(flujo)) <= {"workflow_dispatch", "workflow_call"}
    assert flujo["permissions"] == {"contents": "read"}


@pytest.mark.parametrize(("nombre", "job"), [("prod-seed", "seed"), ("prod-reset", "reset")])
def test_los_de_prod_exigen_environment_etiqueta_y_turno(nombre: str, job: str) -> None:
    definicion = _flujo(nombre)["jobs"][job]

    assert definicion["environment"] == "prod"
    assert definicion["concurrency"] == {"group": "prod-db", "cancel-in-progress": False}
    assert "GITHUB_REF_TYPE" in definicion["steps"][0]["run"]


def test_el_reset_confirma_migra_y_despues_siembra() -> None:
    jobs = _flujo("prod-reset")["jobs"]
    comandos = _comandos(jobs["reset"])

    assert comandos.index("BORRAR-PROD") < comandos.index("tools.reset_prod")
    assert comandos.index("tools.reset_prod") < comandos.index("alembic upgrade head")
    assert jobs["seed"]["needs"] == "reset"
    assert jobs["seed"]["uses"] == "./.github/workflows/prod-seed.yml"


def test_la_semilla_entrega_los_codigos_cifrados() -> None:
    texto = _texto("prod-seed")

    assert "openssl enc -aes-256-cbc -pbkdf2" in texto
    assert "path: ${{ runner.temp }}/codigos.txt.enc" in texto
    assert "retention-days: 1" in texto
    assert "vars.SEED_ADMIN_EMAIL" not in texto  # el correo no se imprime en el log


def test_admin_cli_cubre_dev_y_prod_sin_exponer_datos_personales() -> None:
    flujo = _flujo("admin-cli")
    entradas = _disparadores(flujo)["workflow_dispatch"]["inputs"]
    job = flujo["jobs"]["cli"]

    assert entradas["entorno"]["options"] == ["dev", "prod"]
    assert entradas["comando"]["options"] == ["create-admin", "block-user"]
    assert job["environment"] == "${{ inputs.entorno }}"
    assert "::add-mask::" in job["steps"][0]["run"]
    for paso in job["steps"]:
        for valor in paso.get("env", {}).values():
            assert "inputs.email" not in str(valor)
            assert "inputs.nombre" not in str(valor)
        assert "${{" not in paso.get("run", "")  # nada de entradas interpoladas en el shell


@pytest.mark.parametrize(
    ("entorno", "confirmacion"),
    [("dev", "BORRAR-PROD"), ("prod", "prod"), ("prod", "dev"), ("", "BORRAR-PROD")],
)
def test_reset_prod_exige_prod_y_confirmacion(entorno: str, confirmacion: str, monkeypatch) -> None:
    monkeypatch.setenv("APP_ENV", entorno)
    monkeypatch.setenv("DATABASE_URL_MIGRATOR", "postgresql://localhost/no_existe")

    assert reset_prod.main(["--confirmar", confirmacion]) == 2


def test_reset_prod_exige_la_url_del_migrador(monkeypatch, capsys) -> None:
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.delenv("DATABASE_URL_MIGRATOR", raising=False)

    assert reset_prod.main(["--confirmar", "BORRAR-PROD"]) == 2
    assert "DATABASE_URL_MIGRATOR" in capsys.readouterr().err


def test_reset_prod_camino_feliz_no_imprime_la_url(monkeypatch, capsys) -> None:
    async def falso(url: str) -> tuple[int, int]:
        return 3, 2

    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("DATABASE_URL_MIGRATOR", "postgresql://usuario@servidor/base")
    monkeypatch.setattr(reset_prod.reset_dev, "_ejecutar", falso)

    assert reset_prod.main(["--confirmar", "BORRAR-PROD"]) == 0
    salida = capsys.readouterr().out
    assert "3 tablas y 2 tipos" in salida
    assert "servidor" not in salida
