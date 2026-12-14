"""Alerta al 70 % de la cuota gratuita de Neon en producción (OPS-06, RNF-OPE-01).

Lee el proyecto con `GET https://console.neon.tech/api/v2/projects/{id}` y estima el uso
del periodo actual:

- **Cómputo:** el proyecto tiene el cómputo fijo en 0,25 CU (OPS-02: mínimo = máximo), así
  que las CU-h gastadas son `active_time_seconds / 3600 × 0,25`. El límite gratuito es de
  100 CU-h al mes por proyecto (SRS §13.4).
- **Almacenamiento:** `synthetic_storage_size` (bytes) frente a 0,5 GB (SRS RNF-OPE-01).

Neon advierte que estas cifras no son de facturación y el plan gratuito no tiene un endpoint
de consumo. Por eso el resultado es una **estimación**: el panel de Neon sigue siendo la
fuente de verdad (RNF-OPE-02, revisión semanal).

La clave de la API se lee de `NEON_API_KEY` y nunca se imprime. Solo se imprimen cifras de
uso. En GitHub Actions escribe `porcentaje` y `alerta` en `$GITHUB_OUTPUT`.

    NEON_API_KEY=... NEON_PROJECT_ID=... python -m tools.cuota_neon
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

NEON_API_URL = "https://console.neon.tech/api/v2/projects"
TOPE_CU = 0.25  # OPS-02: autoscaling_limit_min_cu = autoscaling_limit_max_cu
LIMITE_CU_H = 100.0  # SRS §13.4: 100 CU-h/mes por proyecto
LIMITE_BYTES = 512 * 1024 * 1024  # SRS RNF-OPE-01: 0,5 GB
UMBRAL = 70.0  # backlog R2-9: alerta al 70 %
_ID_PROYECTO = re.compile(r"^[a-z0-9-]{1,64}$")


@dataclass(frozen=True)
class Uso:
    """Uso estimado del periodo actual de un proyecto de Neon."""

    cu_h: float
    bytes_guardados: int | None
    inicio_periodo: str

    @property
    def porcentaje_computo(self) -> float:
        """Porcentaje del límite mensual de CU-h."""
        return 100 * self.cu_h / LIMITE_CU_H

    @property
    def porcentaje_almacenamiento(self) -> float | None:
        """Porcentaje del límite de almacenamiento, o None si Neon no lo informa."""
        if not self.bytes_guardados:
            return None
        return 100 * self.bytes_guardados / LIMITE_BYTES

    @property
    def porcentaje(self) -> float:
        """El mayor de los dos porcentajes."""
        return max(self.porcentaje_computo, self.porcentaje_almacenamiento or 0.0)

    @property
    def alerta(self) -> bool:
        """True si alguno de los dos llega al umbral."""
        return self.porcentaje >= UMBRAL


def leer_uso(proyecto: dict[str, Any]) -> Uso:
    """Convierte la respuesta de `GET /projects/{id}` en el uso estimado.

    Args:
        proyecto: Cuerpo JSON de la respuesta (con la clave ``project``).

    Returns:
        El uso estimado del periodo.

    Raises:
        ValueError: Si la respuesta no trae ``active_time_seconds``.
    """
    datos = proyecto.get("project", {})
    activo = datos.get("active_time_seconds")
    if not isinstance(activo, int | float) or activo < 0:
        raise ValueError("La respuesta de Neon no trae active_time_seconds.")
    guardado = datos.get("synthetic_storage_size")
    return Uso(
        cu_h=activo / 3600 * TOPE_CU,
        bytes_guardados=guardado if isinstance(guardado, int) and guardado > 0 else None,
        inicio_periodo=str(datos.get("consumption_period_start", "")),
    )


def consultar_proyecto(id_proyecto: str, api_key: str) -> dict[str, Any]:
    """Pide el proyecto a la API de Neon."""
    peticion = urllib.request.Request(
        f"{NEON_API_URL}/{id_proyecto}",
        headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(peticion, timeout=30) as respuesta:  # noqa: S310 (URL fija https)
            return json.load(respuesta)
    except urllib.error.HTTPError as exc:
        # Solo el código: el cuerpo de error puede repetir datos de la petición
        raise RuntimeError(f"Neon respondió HTTP {exc.code}") from None
    except urllib.error.URLError:
        raise RuntimeError("No se pudo conectar con la API de Neon") from None


def resumen(uso: Uso) -> str:
    """Texto corto, sin secretos, para el log y la alerta."""
    almacenamiento = uso.porcentaje_almacenamiento
    texto_almacenamiento = (
        "sin dato de Neon"
        if almacenamiento is None
        else f"{(uso.bytes_guardados or 0) / 1024**2:.0f} MB de {LIMITE_BYTES / 1024**2:.0f} MB "
        f"({almacenamiento:.1f} %)"
    )
    return (
        f"Cómputo: {uso.cu_h:.1f} CU-h de {LIMITE_CU_H:.0f} ({uso.porcentaje_computo:.1f} %). "
        f"Almacenamiento: {texto_almacenamiento}. "
        f"Periodo desde: {uso.inicio_periodo or 'sin dato'}. Umbral: {UMBRAL:.0f} %."
    )


def _escribir_salida(uso: Uso) -> None:
    ruta = os.environ.get("GITHUB_OUTPUT")
    if not ruta:
        return
    with open(ruta, "a", encoding="utf-8") as salida:
        salida.write(f"porcentaje={uso.porcentaje:.1f}\n")
        salida.write(f"alerta={'true' if uso.alerta else 'false'}\n")
        salida.write(f"resumen={resumen(uso)}\n")


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de la línea de comandos.

    Args:
        argv: Argumentos; por defecto, los del proceso.

    Returns:
        0 si se pudo medir (haya o no alerta), 1 si Neon falló y 2 si falta configuración.
    """
    parser = argparse.ArgumentParser(description="Estima el uso de la cuota gratuita de Neon.")
    parser.add_argument("--proyecto", default=os.environ.get("NEON_PROJECT_ID", ""))
    args = parser.parse_args(argv)

    api_key = os.environ.get("NEON_API_KEY")
    if not api_key:
        print("ERROR: define NEON_API_KEY en el entorno.", file=sys.stderr)
        return 2
    if not _ID_PROYECTO.fullmatch(args.proyecto):
        print("ERROR: define NEON_PROJECT_ID (o --proyecto) con el id del proyecto.", file=sys.stderr)
        return 2
    try:
        uso = leer_uso(consultar_proyecto(args.proyecto, api_key))
    except (RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(resumen(uso))
    if uso.alerta:
        print(f"ALERTA: el uso estimado llegó al {uso.porcentaje:.1f} % de la cuota.")
    _escribir_salida(uso)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
