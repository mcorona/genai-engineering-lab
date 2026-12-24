"""Week 22, activity 6: the tools service of Cloud Run (`herramientas`, ADR 0024 sections 2 and 3).

The worker calls `POST /herramientas` with a Google-signed token; Cloud Run lets only the worker's service account through
before a request gets here. The body is the call that week 19's contract builds for one of the four read tools. Anything
else is refused before a connection exists, and the call goes to week 19's handler, unchanged. `proponer_orden_compra` is
not ported: the approval workflow is not (ADR 0024 section 2).

Each call opens its own connection to Cloud SQL as the service account's IAM database user. The session is read-only and
`legado` is first on its search path from its first statement; the connection is closed when the call ends. The connector
is one for the life of the process. A failure that the handler did not answer becomes a 500 with no text: the shared
server's log keeps the type of the error and its place, never its message.
"""
from __future__ import annotations

import os
import re
import sys
from collections.abc import Callable, Mapping
from functools import partial
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).absolute().parents[2]      # the repository, or the image's /app, which keeps the same paths
for carpeta in ("semana-19", "semana-22"):
    if str(RAIZ / carpeta) not in sys.path:
        sys.path.append(str(RAIZ / carpeta))
from herramientas import catalogo13, guardia_sql  # noqa: E402
from herramientas import handler as H  # noqa: E402
from servicio import registro, servidor  # noqa: E402
from servicio.conexion import Conexion  # noqa: E402
from servicio.servidor import Peticion, Respuesta  # noqa: E402

catalogo13.semana13()  # week 13's module loads now: a missing file stops the start, not the first question
# Week 16's guard refuses query_to_xml and table_to_xml, but not these. Each reads what a text names (a schema, a query, an
# object's number), so the guard's list of objects never sees it, and the role's grants and row security were the only
# control left. They join its refusals in this process; the guard itself is week 16's to change.
FUNCIONES_QUE_LEEN_UN_TEXTO = ("schema_to_xml", "database_to_xml", "cursor_to_xml", "ts_stat", "ts_rewrite", "loread",
                               "lowrite")
guardia_sql.sql_lectura.FORBIDDEN_FUNCS += FUNCIONES_QUE_LEEN_UN_TEXTO

SERVICIO = "herramientas"
RUTA = "/herramientas"
VARIABLES = ("PROYECTO", "REGION", "INSTANCIA_CLOUD_SQL", "USUARIO_BD")
# An IAM database user of a service account: its email without .gserviceaccount.com (the loader's pattern, activity 5).
USUARIO_BD = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]@[a-z][a-z0-9-]{4,28}[a-z0-9]\.iam")
# The connector's limit for the Cloud SQL Admin API calls of a connection. The connector dials without a limit of its own,
# so the request timeout of Cloud Run (60 s) is the last bound: two connections of one call fit in it (see the tests).
TIMEOUT_CONEXION_S = 15
# The session's defaults. pg8000 sends them in the startup message: the role has none of its own (activity 5).
SESION = {"default_transaction_read_only": "on", "search_path": H.ESQUEMA}
# The body of each read tool: exactly these keys and types, as contrato.entrada_de_herramienta builds them.
LECTURAS = {"describir_esquema": {}, "ejecutar_sql": {"sql": str},
            "buscar_regla_negocio": {"argumentos": dict}, "muestrear_valores": {"argumentos": dict}}


class ConfiguracionNoValida(Exception):
    """A variable is missing, blank or not an IAM database user. The message is the name only: a value may be a secret."""

    def __init__(self, variable: str) -> None:
        super().__init__(variable)
        self.variable = variable


def configuracion(entorno: Mapping[str, str]) -> dict[str, str]:
    """The four values without surrounding blanks. Any of them missing or blank stops the start."""
    valores = {}
    for nombre in VARIABLES:
        valores[nombre] = (entorno.get(nombre) or "").strip()
        if not valores[nombre]:
            raise ConfiguracionNoValida(nombre)
    if not USUARIO_BD.fullmatch(valores["USUARIO_BD"]):
        raise ConfiguracionNoValida("USUARIO_BD")
    return valores


def _conector() -> Any:
    """The Cloud SQL connector, built once at start. Its refresh is lazy: Cloud Run gives CPU only during a request."""
    from google.cloud.sql.connector import Connector  # the SDK is needed only to connect
    return Connector(timeout=TIMEOUT_CONEXION_S, refresh_strategy="lazy")


def abrir(conector: Any, cfg: Mapping[str, str]) -> Conexion:
    """One connection for one call, as the IAM database user. The session asks for its defaults at the start, so no
    statement of the call runs before them."""
    return Conexion(conector.connect(cfg["INSTANCIA_CLOUD_SQL"], "pg8000", user=cfg["USUARIO_BD"], db="postgres",
                                     enable_iam_auth=True, ip_type="psc", startup_params=SESION))


def _forma_valida(cuerpo: dict, campos: dict[str, type]) -> bool:
    return set(cuerpo) == {"herramienta", *campos} and all(isinstance(cuerpo[c], t) for c, t in campos.items())


def _invalida() -> Respuesta:
    return Respuesta(400, {"error": "cuerpo_invalido"}, ruta=SERVICIO)


def atender(peticion: Peticion, conectar: Callable[[], Any]) -> Respuesta:
    """One request. Only `POST /herramientas` with exactly one read tool's body reaches the handler. A name that is not a
    read tool gets the handler's own answer for an unknown tool, and no connection opens for it."""
    if (peticion.metodo, peticion.ruta) != ("POST", RUTA):
        return Respuesta(404, {"error": "no_encontrada"})
    cuerpo = registro.objeto_json(peticion.cuerpo)
    nombre = cuerpo.get("herramienta") if cuerpo is not None else None
    if not isinstance(nombre, str):
        return _invalida()
    if nombre not in LECTURAS:
        return Respuesta(200, {"error": "herramienta_desconocida"}, ruta=SERVICIO)
    if not _forma_valida(cuerpo, LECTURAS[nombre]):
        return _invalida()
    resultado = H.handler(cuerpo, None, conectar=conectar, iniciar=None, objetos=H.OBJETOS)
    return Respuesta(200, resultado, ruta=SERVICIO)


def construir(entorno: Mapping[str, str], crear_conector: Callable[[], Any]) -> Callable[[Peticion], Respuesta]:
    """The function that answers the requests, once the configuration is checked and the one connector is built."""
    cfg = configuracion(entorno)
    conector = crear_conector()
    return partial(atender, conectar=lambda: abrir(conector, cfg))


def main(entorno: Mapping[str, str] = os.environ, crear_conector: Callable[[], Any] = _conector,
         servir: Callable[..., None] = servidor.servir) -> int:
    try:
        responder = construir(entorno, crear_conector)
    except ConfiguracionNoValida as error:
        registro.escribir({"severity": "ERROR", "servicio": SERVICIO, "arranque": "variable_no_valida",
                           "variable": error.variable})
        return 1
    servir(responder, servicio=SERVICIO)
    return 0


if __name__ == "__main__":
    sys.exit(main())
