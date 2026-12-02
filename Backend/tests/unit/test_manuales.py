"""SM-01: los manuales de usuario citan textos que existen en la aplicación.

Cada texto entre «» de los manuales de ``docs/manuales/`` debe aparecer tal cual en el código de la
web (``frontend/src``) o del escritorio (``desktop/src/main``). Así un manual no se queda con
mensajes que la aplicación ya no muestra (lista de validación de QA-19, sección 4). ``<equipo>`` y
similares marcan un dato que cambia. También se comprueba que las imágenes y los enlaces relativos
de los manuales apunten a archivos que existen.
"""

import asyncio
import re
from pathlib import Path

import pytest

from app.errors import CATALOGO, ErrorCode
from app.services.passwords import PasswordPolicyError, validate_password_policy
from app.services.usuarios import crear_admin

RAIZ = Path(__file__).resolve().parents[3]
CARPETA = RAIZ / "docs" / "manuales"
MANUALES = ("manual-estudiante.md", "manual-administrador.md", "manual-ti.md")

_CITA = re.compile(r"«([^«»]+)»")
_MARCADOR = re.compile(r"<[^<>]+>")
_JAVA_CONCATENACION = re.compile(r'"\s*\+\s*"')
_ESPACIOS = re.compile(r"\s+")
# Prefijo de cita de Markdown («> »): no es parte del texto citado cuando la cita ocupa varias líneas.
_PREFIJO_CITA_MD = re.compile(r"^\s*>\s?", re.MULTILINE)
# Enlaces e imágenes de Markdown: [texto](destino) y ![texto](destino).
_ENLACE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")


def _normalizar(texto: str) -> str:
    return _ESPACIOS.sub(" ", texto)


def _leer(nombre: str) -> str:
    return (CARPETA / nombre).read_text(encoding="utf-8")


def _corpus() -> str:
    """Código de la web y del escritorio, con espacios y saltos de línea unificados."""
    partes: list[str] = []
    for ruta in sorted((RAIZ / "frontend" / "src").rglob("*")):
        if ruta.suffix in {".vue", ".ts"} and "__tests__" not in ruta.parts and "mocks" not in ruta.parts:
            partes.append(ruta.read_text(encoding="utf-8"))
    for ruta in sorted((RAIZ / "desktop" / "src" / "main").rglob("*")):
        if ruta.suffix in {".java", ".fxml"}:
            texto = ruta.read_text(encoding="utf-8")
            # "texto " + "partido" en Java es un solo mensaje en pantalla
            texto = _JAVA_CONCATENACION.sub("", texto).replace("\\n", " ")
            partes.append(texto)
    return _normalizar("\n".join(partes))


CORPUS = _corpus()
CITAS = sorted(
    {
        (manual, _normalizar(cita.strip()))
        for manual in MANUALES
        for cita in _CITA.findall(_PREFIJO_CITA_MD.sub("", _leer(manual)))
    }
)
ENLACES = sorted(
    {
        (manual, destino)
        for manual in MANUALES
        for destino in _ENLACE.findall(_leer(manual))
        if not destino.startswith(("http://", "https://", "#", "mailto:"))
    }
)


@pytest.mark.parametrize("manual", MANUALES)
def test_cada_manual_cita_mensajes(manual: str) -> None:
    """Protege contra un cambio de formato que deje la prueba sin nada que revisar."""
    assert sum(1 for nombre, _ in CITAS if nombre == manual) >= 20


@pytest.mark.parametrize(("manual", "cita"), CITAS)
def test_cada_mensaje_citado_existe_en_la_aplicacion(manual: str, cita: str) -> None:
    fragmentos = [f.strip() for f in _MARCADOR.split(cita) if f.strip()]

    faltan = [f for f in fragmentos if f not in CORPUS]

    assert not faltan, f"{manual}: no está en frontend/src ni en desktop/src/main: {faltan}"


@pytest.mark.parametrize(("manual", "destino"), ENLACES)
def test_cada_enlace_relativo_existe(manual: str, destino: str) -> None:
    archivo = destino.split("#", 1)[0]

    assert (CARPETA / archivo).is_file(), f"{manual}: el enlace {destino} no apunta a un archivo"


ADMIN = _leer("manual-administrador.md")
_FILA_ERROR = re.compile(r"^\| `([A-Z_]+)` \| (\d{3}) \|", re.MULTILINE)
_ERROR_CLI = re.compile(r"`ERROR: ([^`]+)`")
FILAS_ERROR = _FILA_ERROR.findall(ADMIN)


def _mensajes_armados_del_cli() -> list[str]:
    """Mensajes que el código arma con constantes: se obtienen ejecutando sus validaciones."""
    mensajes: list[str] = []
    try:
        validate_password_policy("corta")
    except PasswordPolicyError as exc:
        mensajes.append(str(exc))
    try:
        # Falla en la validación del nombre, antes de tocar la base de datos.
        asyncio.run(crear_admin(None, email="persona@dominio.invalid", nombre=" ", password="x"))  # type: ignore[arg-type]
    except ValueError as exc:
        mensajes.append(str(exc))
    return mensajes


CODIGO_CLI = "\n".join(
    [
        *(
            (RAIZ / "Backend" / archivo).read_text(encoding="utf-8")
            for archivo in ("tools/admin_cli.py", "app/services/usuarios.py")
        ),
        *_mensajes_armados_del_cli(),
    ]
)


def test_el_anexo_de_errores_tiene_filas() -> None:
    assert len(FILAS_ERROR) >= 15


@pytest.mark.parametrize(("codigo", "http"), FILAS_ERROR)
def test_cada_error_del_anexo_coincide_con_el_catalogo(codigo: str, http: str) -> None:
    """El anexo del manual del administrador usa códigos y estados HTTP reales de la API."""
    assert codigo in {c.value for c in ErrorCode}, f"{codigo} no está en el catálogo de la API"
    assert CATALOGO[ErrorCode(codigo)].status == int(http)


@pytest.mark.parametrize("mensaje", sorted(set(_ERROR_CLI.findall(ADMIN))))
def test_cada_mensaje_del_cli_existe(mensaje: str) -> None:
    assert mensaje in CODIGO_CLI, f"El CLI no muestra «ERROR: {mensaje}»"
