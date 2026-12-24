"""Week 22, activity 6: the identity file and the local files that sit next to it (ADR 0024, section 6).

The identity file has exactly two lines, EMISOR_JWT (the issuer, no trailing slash) and CLIENTE_JWT (the app client
id), and mode 0600. It lives outside the repository. The values come from the stack's outputs and are checked once,
where they enter this module. Nothing here calls AWS: nube.py does that.
"""
from __future__ import annotations

import os
import re
import stat
from pathlib import Path

REGION = "us-east-1"
CLAVE_EMISOR = "EMISOR_JWT"
CLAVE_CLIENTE = "CLIENTE_JWT"
EMISOR_RE = re.compile(rf"https://cognito-idp\.{REGION}\.amazonaws\.com/({REGION}_[A-Za-z0-9]{{1,64}})")
# Cognito app client ids are lowercase letters and digits; the length is checked loosely, the shape strictly.
CLIENTE_RE = re.compile(r"[a-z0-9]{20,40}")
# The charset that semana-21/arnes/ronda2.py accepts for a token.
TOKEN_RE = re.compile(r"[A-Za-z0-9._~+/=-]{1,4096}")


class ErrorIdentidad(Exception):
    """A refusal. Its message names what is wrong, never a value."""


def carpeta_de_config() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "semana22"


def validar(datos: dict[str, str]) -> dict[str, str]:
    emisor = datos.get(CLAVE_EMISOR, "")
    cliente = datos.get(CLAVE_CLIENTE, "")
    if not EMISOR_RE.fullmatch(emisor):
        raise ErrorIdentidad(f"{CLAVE_EMISOR} is not the issuer of a pool in {REGION}")
    if not CLIENTE_RE.fullmatch(cliente):
        raise ErrorIdentidad(f"{CLAVE_CLIENTE} is not an app client id")
    return {CLAVE_EMISOR: emisor, CLAVE_CLIENTE: cliente}


def datos_de_salidas(salidas: list[dict]) -> dict[str, str]:
    valores = {salida["OutputKey"]: salida["OutputValue"] for salida in salidas}
    if "EmisorJwt" not in valores or "ClienteJwt" not in valores:
        raise ErrorIdentidad("the stack lacks the EmisorJwt or the ClienteJwt output")
    return validar({CLAVE_EMISOR: valores["EmisorJwt"], CLAVE_CLIENTE: valores["ClienteJwt"]})


def pool_de(emisor: str) -> str:
    return emisor.rsplit("/", 1)[1]


def leer_privado(ruta: Path) -> list[str]:
    """The lines of a file that must be mode 0600 (identity, passwords, tokens). Any other mode is refused."""
    if not ruta.exists():
        raise ErrorIdentidad(f"there is no {ruta.name}")
    modo = stat.S_IMODE(ruta.stat().st_mode)
    if modo != 0o600:
        raise ErrorIdentidad(f"{ruta.name} must be mode 0600, not {modo:04o}")
    return ruta.read_text(encoding="utf-8").splitlines()


def claves_privadas(ruta: Path) -> dict[str, str]:
    return dict(linea.split("=", 1) for linea in leer_privado(ruta) if "=" in linea)


def leer_identidad(ruta: Path) -> tuple[str, str]:
    """(pool id, app client id) read from the identity file, which must have exactly the two lines, in order."""
    pares = [linea.split("=", 1) for linea in leer_privado(ruta)]
    if any(len(par) != 2 for par in pares) or [par[0] for par in pares] != [CLAVE_EMISOR, CLAVE_CLIENTE]:
        raise ErrorIdentidad(f"{ruta.name} must have exactly {CLAVE_EMISOR} and {CLAVE_CLIENTE}")
    valores = validar(dict(pares))
    return pool_de(valores[CLAVE_EMISOR]), valores[CLAVE_CLIENTE]


def escribir_privado(ruta: Path, texto: str) -> None:
    """Writes a new file of mode 0600. A symbolic link at the path is removed, never followed; O_EXCL refuses a race."""
    ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    ruta.unlink(missing_ok=True)
    descriptor = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as archivo:
        archivo.write(texto)


def escribir_identidad(ruta: Path, datos: dict[str, str], archivo_usuarios: Path, archivo_tokens: Path) -> None:
    """Writes the identity file. A different pool makes the passwords and tokens of the old one stale, so they go."""
    datos = validar(datos)
    anterior = leer_identidad(ruta)[0] if ruta.exists() else None
    if anterior != pool_de(datos[CLAVE_EMISOR]):
        archivo_usuarios.unlink(missing_ok=True)
        archivo_tokens.unlink(missing_ok=True)
    escribir_privado(ruta, f"{CLAVE_EMISOR}={datos[CLAVE_EMISOR]}\n{CLAVE_CLIENTE}={datos[CLAVE_CLIENTE]}\n")


def borrar_locales(*rutas: Path) -> list[str]:
    """Removes the local files and returns the names of the ones that existed."""
    quitados = []
    for ruta in rutas:
        if ruta.exists() or ruta.is_symlink():
            ruta.unlink()
            quitados.append(ruta.name)
    return quitados
