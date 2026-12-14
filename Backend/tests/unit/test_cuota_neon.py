"""Alerta de la cuota de Neon (OPS-06): sin red y sin clave real."""

from pathlib import Path

import pytest
import yaml

from tools import cuota_neon
from tools.cuota_neon import LIMITE_BYTES, leer_uso, main

FLUJO = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "cuota-neon.yml"
HORA = 3600


def _proyecto(horas_activas: float, bytes_guardados: int = 0) -> dict:
    return {
        "project": {
            "id": "proyecto-prueba",
            "active_time_seconds": int(horas_activas * HORA),
            "synthetic_storage_size": bytes_guardados,
            "consumption_period_start": "2026-12-01T00:00:00Z",
        }
    }


def test_las_cu_h_salen_del_tiempo_activo_con_el_tope_de_0_25() -> None:
    uso = leer_uso(_proyecto(horas_activas=200))

    assert uso.cu_h == pytest.approx(50)
    assert uso.porcentaje_computo == pytest.approx(50)
    assert uso.alerta is False


@pytest.mark.parametrize(("horas", "alerta"), [(279, False), (280, True), (400, True)])
def test_alerta_desde_el_70_por_ciento_del_computo(horas: float, alerta: bool) -> None:
    assert leer_uso(_proyecto(horas_activas=horas)).alerta is alerta


def test_el_almacenamiento_tambien_dispara_la_alerta() -> None:
    uso = leer_uso(_proyecto(horas_activas=1, bytes_guardados=int(LIMITE_BYTES * 0.75)))

    assert uso.porcentaje_almacenamiento == pytest.approx(75)
    assert uso.alerta is True


def test_sin_dato_de_almacenamiento_solo_cuenta_el_computo() -> None:
    uso = leer_uso(_proyecto(horas_activas=4))

    assert uso.porcentaje_almacenamiento is None
    assert "sin dato de Neon" in cuota_neon.resumen(uso)


def test_respuesta_sin_tiempo_activo_se_rechaza() -> None:
    with pytest.raises(ValueError):
        leer_uso({"project": {}})


def test_main_escribe_la_salida_de_actions_sin_imprimir_la_clave(capsys, monkeypatch, tmp_path) -> None:
    salida = tmp_path / "salida.txt"
    monkeypatch.setenv("NEON_API_KEY", "clave-de-prueba")
    monkeypatch.setenv("GITHUB_OUTPUT", str(salida))
    monkeypatch.setattr(cuota_neon, "consultar_proyecto", lambda _id, _clave: _proyecto(300))

    assert main(["--proyecto", "proyecto-prueba"]) == 0

    texto = capsys.readouterr().out
    assert "ALERTA" in texto
    assert "clave-de-prueba" not in texto
    lineas = salida.read_text(encoding="utf-8").splitlines()
    assert "alerta=true" in lineas
    assert "porcentaje=75.0" in lineas


def test_main_sin_clave_no_llama_a_neon(monkeypatch) -> None:
    monkeypatch.delenv("NEON_API_KEY", raising=False)
    monkeypatch.setattr(cuota_neon, "consultar_proyecto", pytest.fail)

    assert main(["--proyecto", "proyecto-prueba"]) == 2


def test_main_rechaza_un_id_de_proyecto_raro(monkeypatch) -> None:
    monkeypatch.setenv("NEON_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(cuota_neon, "consultar_proyecto", pytest.fail)

    assert main(["--proyecto", "../otra/ruta"]) == 2


def test_main_informa_el_fallo_de_neon(capsys, monkeypatch) -> None:
    def falla(_id: str, _clave: str) -> dict:
        raise RuntimeError("Neon respondió HTTP 401")

    monkeypatch.setenv("NEON_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(cuota_neon, "consultar_proyecto", falla)

    assert main(["--proyecto", "proyecto-prueba"]) == 1
    assert "HTTP 401" in capsys.readouterr().err


def test_el_workflow_corre_a_diario_con_permisos_minimos() -> None:
    flujo = yaml.safe_load(FLUJO.read_text(encoding="utf-8"))
    disparadores = flujo["on"] if "on" in flujo else flujo[True]
    job = flujo["jobs"]["cuota"]

    assert set(disparadores) == {"schedule", "workflow_dispatch"}
    assert flujo["permissions"] == {"contents": "read", "issues": "write"}
    assert job["environment"] == "monitoreo"
    for paso in job["steps"]:
        assert "secrets." not in paso.get("run", "")  # los secretos solo entran por env
