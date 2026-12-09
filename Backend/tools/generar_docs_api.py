"""Generador de documentación HTML estática a partir de ``Backend/openapi.yaml``.

Uso desde ``Backend/``:
    python -m tools.generar_docs_api
    python -m tools.generar_docs_api --check
"""

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any

import yaml

RAIZ_BACKEND = Path(__file__).resolve().parents[1]
RAIZ_REPO = RAIZ_BACKEND.parent
RUTA_OPENAPI = RAIZ_BACKEND / "openapi.yaml"
RUTA_SALIDA = RAIZ_REPO / "docs" / "api" / "index.html"
REDOC_CDN = "https://cdn.jsdelivr.net/npm/redoc@2.2.0/bundles/redoc.standalone.js"


def cargar_contrato(ruta: Path = RUTA_OPENAPI) -> dict[str, Any]:
    """Carga el contrato OpenAPI YAML como diccionario.

    Args:
        ruta: Ruta al archivo ``openapi.yaml``.

    Returns:
        Diccionario con la especificación OpenAPI.
    """
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    if not isinstance(datos, dict):
        raise ValueError("El archivo OpenAPI debe contener un objeto YAML en la raíz.")
    return datos


def renderizar_html(spec: dict[str, Any]) -> str:
    """Genera el HTML estático de ReDoc con la especificación incrustada.

    Args:
        spec: Especificación OpenAPI cargada desde el contrato.

    Returns:
        Documento HTML listo para abrir en cualquier navegador.
    """
    titulo = html.escape(str(spec.get("info", {}).get("title", "API Documentation")))
    version = html.escape(str(spec.get("info", {}).get("version", "")))
    spec_json = json.dumps(spec, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{titulo} (v{version})</title>
  <style>
    body {{
      margin: 0;
      padding: 0;
    }}
  </style>
</head>
<body>
  <div id="redoc-container"></div>
  <script id="openapi-spec" type="application/json">
{spec_json}
  </script>
  <script src="{REDOC_CDN}"></script>
  <script>
    const specElement = document.getElementById("openapi-spec");
    const spec = JSON.parse(specElement.textContent);
    Redoc.init(spec, {{ expandResponses: "200,201" }}, document.getElementById("redoc-container"));
  </script>
</body>
</html>
"""


def generar_docs_api(
    *,
    ruta_openapi: Path = RUTA_OPENAPI,
    ruta_salida: Path = RUTA_SALIDA,
) -> Path:
    """Genera ``docs/api/index.html`` a partir de ``Backend/openapi.yaml``.

    Args:
        ruta_openapi: Archivo fuente del contrato OpenAPI.
        ruta_salida: Ruta destino del HTML estático.

    Returns:
        La ruta del archivo HTML generado.
    """
    contenido = renderizar_html(cargar_contrato(ruta_openapi))
    ruta_salida.parent.mkdir(parents=True, exist_ok=True)
    ruta_salida.write_text(contenido, encoding="utf-8")
    return ruta_salida


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada CLI para generar o verificar ``docs/api/index.html``.

    Args:
        argv: Argumentos de línea de comandos.

    Returns:
        Código de salida (``0`` si todo está al día o se generó bien; ``1`` si
        ``--check`` detecta diferencias).
    """
    parser = argparse.ArgumentParser(description="Genera docs/api/index.html desde Backend/openapi.yaml")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verifica que docs/api/index.html esté sincronizado sin modificarlo.",
    )
    args = parser.parse_args(argv)

    esperado = renderizar_html(cargar_contrato())
    if args.check:
        if not RUTA_SALIDA.exists() or RUTA_SALIDA.read_text(encoding="utf-8") != esperado:
            print("docs/api/index.html está desactualizado respecto a Backend/openapi.yaml.", file=sys.stderr)
            return 1
        print("docs/api/index.html está al día.")
        return 0

    salida = generar_docs_api()
    print(f"Documentación generada en {salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
