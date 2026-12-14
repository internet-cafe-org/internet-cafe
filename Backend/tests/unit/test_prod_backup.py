"""Workflow de respaldo de prod (OPS-09): sin red, sin base y sin GitHub."""

from pathlib import Path

import yaml

FLUJO = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "prod-backup.yml"


def _flujo() -> dict:
    return yaml.safe_load(FLUJO.read_text(encoding="utf-8"))


def _comandos() -> str:
    return "\n".join(paso.get("run", "") for paso in _flujo()["jobs"]["respaldo"]["steps"])


def test_solo_se_corre_a_mano_con_permisos_minimos() -> None:
    flujo = _flujo()
    disparadores = flujo["on"] if "on" in flujo else flujo[True]

    assert set(disparadores) == {"workflow_dispatch"}
    assert flujo["permissions"] == {"contents": "read"}


def test_exige_environment_etiqueta_de_main_y_turno() -> None:
    job = _flujo()["jobs"]["respaldo"]

    assert job["environment"] == "prod"
    assert job["concurrency"] == {"group": "prod-db", "cancel-in-progress": False}
    assert "GITHUB_REF_TYPE" in job["steps"][0]["run"]
    assert "merge-base --is-ancestor" in _comandos()


def test_respalda_comprueba_y_cifra_antes_de_publicar() -> None:
    comandos = _comandos()

    assert comandos.index("pg_dump") < comandos.index("pg_restore") < comandos.index("openssl enc")
    assert "-pass env:RESPALDO_CLAVE" in comandos


def test_solo_publica_el_archivo_cifrado_por_un_dia() -> None:
    pasos = _flujo()["jobs"]["respaldo"]["steps"]
    publicar = next(p for p in pasos if p.get("uses", "").startswith("actions/upload-artifact"))

    assert publicar["with"]["retention-days"] == 1
    assert "respaldo-prod.dump.enc" in publicar["with"]["path"]
    assert "respaldo-prod.dump\n" not in publicar["with"]["path"]


def test_no_borra_ni_migra_nada() -> None:
    comandos = _comandos()

    for prohibido in ("tools.reset_prod", "alembic", "DROP ", "pg_restore --dbname", "--clean"):
        assert prohibido not in comandos
    for paso in _flujo()["jobs"]["respaldo"]["steps"]:
        assert "${{" not in paso.get("run", "")  # los secretos solo entran por env
