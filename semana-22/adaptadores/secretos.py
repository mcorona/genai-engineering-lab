"""Week 22, activity 4: the secret adapter behind the loader's `_secreto(arn)` (week 19, infra/loader/handler.py).

`PROVEEDOR_SECRETOS`: "aws" (default) reads a Secrets Manager JSON secret; "archivo" reads the one value Cloud Run
mounts as a file in the `cargador` job (ADR 0024 §7): the Cloud SQL `postgres` password. The file is read whole, at
most MAX_BYTES, with no trailing newline; an empty, multi-line or control-character value is refused. Nothing here
logs a path or a value. No credentials key file is read: services use Application Default Credentials or Workload
Identity.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Callable

from .opciones import opcion

PROVEEDOR_SECRETOS = "PROVEEDOR_SECRETOS"
PROVEEDORES = ("aws", "archivo")
POR_OMISION = "aws"
MAX_BYTES = 4096
USUARIO_BD = "postgres"      # the Cloud SQL user the cargador connects as


def proveedor(entorno: Mapping[str, str]) -> str:
    return opcion(entorno, PROVEEDOR_SECRETOS, PROVEEDORES, POR_OMISION)


def leer_archivo(ruta: str) -> str:
    """The secret value from a mounted file: one printable line, no blanks; anything else is refused."""
    datos = Path(ruta).read_bytes()
    if len(datos) > MAX_BYTES:
        raise ValueError("secret file is too large")
    try:
        texto = datos.decode("utf-8").rstrip("\n")
    except UnicodeDecodeError:
        raise ValueError("secret file is not UTF-8 text") from None
    if not texto or any(ord(c) <= 32 or ord(c) == 127 for c in texto):
        raise ValueError("secret file does not hold one value")
    return texto


def secreto_de_archivo(ruta: str) -> Callable[[], dict]:
    """The loader's secret dict from the mounted file: the `postgres` user and the file's value as its password."""
    def leer() -> dict:
        return {"username": USUARIO_BD, "password": leer_archivo(ruta)}
    return leer


def secreto_de_aws(cliente: Any, arn: str) -> Callable[[], dict]:
    """Week 19's `_secreto`: the Secrets Manager JSON as a dict."""
    def leer() -> dict:
        return json.loads(cliente.get_secret_value(SecretId=arn)["SecretString"])
    return leer


def crear(proveedor: str, *, cliente: Any = None, arn: str | None = None, ruta: str | None = None) -> Callable[[], dict]:
    if proveedor == "aws":
        if cliente is None or not arn:
            raise ValueError("aws secrets need a client and the secret's ARN")
        return secreto_de_aws(cliente, arn)
    if proveedor == "archivo":
        if not ruta:
            raise ValueError("archivo secrets need the mounted file's path")
        return secreto_de_archivo(ruta)
    raise ValueError(f"unknown secret provider: {proveedor}")
