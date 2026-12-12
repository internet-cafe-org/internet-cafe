"""Vacía el esquema `app` de producción antes de volver a migrar y sembrar (QA-18, OPS-12).

Borra lo mismo que ``tools.reset_dev`` (tablas y tipos enum propios del rol migrador, en una
sola transacción), pero con guardas propias: ``reset_dev`` sigue negándose a tocar prod.
Después hay que correr ``alembic upgrade head`` y ``tools.seed_piloto``; el workflow
``prod-reset`` lo hace.

Solo corre con APP_ENV=prod y ``--confirmar BORRAR-PROD``. Conecta con DATABASE_URL_MIGRATOR.

    APP_ENV=prod DATABASE_URL_MIGRATOR=... python -m tools.reset_prod --confirmar BORRAR-PROD
"""

import argparse
import asyncio
import os
import sys

from tools import reset_dev

CONFIRMACION = "BORRAR-PROD"


def _info(mensaje: str) -> None:
    sys.stdout.write(f"{mensaje}\n")


def _error(mensaje: str) -> None:
    sys.stderr.write(f"ERROR: {mensaje}\n")


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de la línea de comandos.

    Args:
        argv: Argumentos; por defecto, los del proceso.

    Returns:
        Código de salida del proceso.
    """
    parser = argparse.ArgumentParser(description="Vacía el esquema app de producción.")
    parser.add_argument("--confirmar", required=True, help=f'Escribe "{CONFIRMACION}" para confirmar.')
    args = parser.parse_args(argv)

    if os.environ.get("APP_ENV") != "prod" or args.confirmar != CONFIRMACION:
        _error(f"este reset solo corre con APP_ENV=prod y --confirmar {CONFIRMACION}.")
        return 2
    url = os.environ.get("DATABASE_URL_MIGRATOR")
    if not url:
        _error("define DATABASE_URL_MIGRATOR en el entorno.")
        return 2

    tablas, tipos = asyncio.run(reset_dev._ejecutar(url))
    _info(f"Esquema {reset_dev.ESQUEMA} de prod vaciado: {tablas} tablas y {tipos} tipos borrados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
