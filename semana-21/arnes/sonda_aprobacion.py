"""Week 21, activity 8: the approval probe of round 2 (sonda_aprobacion), H7's log-delivery execution.

After the burst, the operator starts one approval-workflow execution through the deployed tools function: `elegir`
reads the first SKU without a pending order and the first warehouse with three fixed read-only queries,
`entrada_de_la_sonda` builds a fixed proposal (quantity 1, a fixed reason and required date 2026-12-31) and
`invocar` sends it as the direct payload of `proponer_orden_compra` (`contrato.entrada_de_herramienta`) with the fixed
requester `sonda-ronda2`. The probe proposes only: the entry must carry exactly the five writer fields and pass the
workflow's own validation (`escritor_orden.validar_propuesta`), only the writer's normalized values are sent, the
payload has no decision field, and this module
has no path that approves or rejects anything. The pending order it starts is dropped by the teardown; the verifier
later reads the approval log group for the execution's delivered events. The probe is not scored.

Simulation by default (`--si` invokes the tools function and refuses without `--perfil` or `S19_PERFIL`). `fecha_utc`
is taken before the invoke and written as `%Y-%m-%dT%H:%M:%SZ` (ruling R5) so the verifier's `--entrega-desde` window
covers the execution's first events. The record `sonda_aprobacion.json` carries `fecha_utc`, `solicitud_id`,
`estado`, `sku`, `cedis` and `solicitante` under `semana-21/resultados/` by default (ruling R8). Answers from the
tools function are data: shapes are checked fail-closed, errors carry fixed messages and never quote a remote
message, and no token or account id is written.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

_DIR = Path(__file__).absolute().parent
_RAIZ = _DIR.parents[1]
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))
if str(_RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(_RAIZ / "semana-19"))   # last, for comun (shared)

from aws_desplegado import aws_de as _aws_de  # noqa: E402
from comun.cargar import cargar_una_vez  # noqa: E402

_CONTRATO = cargar_una_vez("ronda2_contrato_herramientas", _RAIZ / "semana-19" / "herramientas" / "contrato.py")
_ESCRITOR = cargar_una_vez("ronda2_escritor_orden", _RAIZ / "semana-19" / "agente" / "escritor_orden.py")

SOLICITANTE = "sonda-ronda2"
SQL_SKUS = "SELECT art_cd FROM legado.artmst ORDER BY art_cd LIMIT 20"
SQL_PENDIENTES = "SELECT ocp_art FROM legado.ocpcab WHERE ocp_sts = 'PENDING_APPROVAL'"
SQL_ALMACEN = "SELECT alm_id FROM legado.almmst ORDER BY alm_id LIMIT 1"
HERRAMIENTA = "proponer_orden_compra"
CAMPOS_PROPUESTA = frozenset({"sku", "cantidad", "motivo", "cedis", "fecha_requerida"})
_SOLICITUD_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")  # printable id: no paths, controls or spaces
CANTIDAD = 1
MOTIVO = "Sonda ronda 2: propuesta para verificar la entrega de logs de la aprobación; no aprobar."
FECHA_REQUERIDA = "2026-12-31"
SALIDA = Path(__file__).absolute().parents[1] / "resultados" / "sonda_aprobacion.json"


def _respuesta_sin_error(respuesta, consulta: str) -> dict:
    """A tools answer as a mapping without `error`; a failed answer raises without quoting it."""
    if not isinstance(respuesta, dict) or "error" in respuesta:
        raise ValueError(f"the tools function failed to answer {consulta}")
    return respuesta


def _filas(respuesta, consulta: str) -> list:
    """The complete one-column rows of one read-only query: not truncated, a list of one-value lists."""
    cuerpo = _respuesta_sin_error(respuesta, consulta)
    filas = cuerpo.get("filas")
    if cuerpo.get("truncado") is not False or not isinstance(filas, list):
        raise ValueError(f"the answer to {consulta} is not a complete row list")
    if any(not isinstance(f, list) or len(f) != 1 for f in filas):
        raise ValueError(f"the answer to {consulta} has a malformed row")
    return filas


def _textos(filas: list, nombre: str) -> list[str]:
    """The non-empty strings of one-column rows."""
    valores = []
    for (valor,) in filas:
        if not isinstance(valor, str) or not valor:
            raise ValueError(f"{nombre} carries a non-string or empty value")
        valores.append(valor)
    return valores


def _almacen(ejecutar_sql) -> int:
    """The first warehouse id of legado.almmst: exactly one positive integer row."""
    filas = _filas(ejecutar_sql(SQL_ALMACEN), "the warehouse")
    if len(filas) != 1:
        raise ValueError("the warehouse query must return exactly one row")
    valor = filas[0][0]
    if type(valor) is not int or valor < 1:
        raise ValueError("the warehouse id is not a positive integer")
    return valor


def elegir(ejecutar_sql) -> tuple[str, int]:
    """(first SKU without a pending order, first warehouse) from the three fixed read-only queries. A failed,
    truncated or malformed answer, an empty SKU list, every SKU pending or no valid warehouse raises ValueError
    before anything is proposed."""
    skus = _textos(_filas(ejecutar_sql(SQL_SKUS), "the SKU list"), "the SKU list")
    if not skus:
        raise ValueError("the SKU list is empty: no SKU to propose")
    pendientes = set(_textos(_filas(ejecutar_sql(SQL_PENDIENTES), "the pending orders"), "the pending orders"))
    elegido = next((sku for sku in skus if sku not in pendientes), None)
    if elegido is None:
        raise ValueError("every listed SKU has a pending order")
    return elegido, _almacen(ejecutar_sql)


def entrada_de_la_sonda(sku: str, cedis: int) -> dict:
    """The probe's proposal entry: exactly the five writer fields, quantity 1, fixed reason and required date."""
    return {"sku": sku, "cantidad": CANTIDAD, "motivo": MOTIVO, "cedis": cedis, "fecha_requerida": FECHA_REQUERIDA}


def _payload_de_la_sonda(entrada, solicitante: str) -> dict:
    """The direct tools payload for `proponer_orden_compra`: exactly the five writer fields, validated by the
    workflow's writer before any invoke, sending only the writer's normalized values (stripped text, links and
    encoded payloads removed from the reason) and its normalized requester."""
    if not isinstance(entrada, dict) or set(entrada) != CAMPOS_PROPUESTA:
        raise ValueError("the probe entry must carry exactly the five proposal fields")
    valida = _ESCRITOR.validar_propuesta({**entrada, "solicitante": solicitante})
    normalizada = {"sku": valida["sku"], "cantidad": valida["qty"], "motivo": valida["reason"],
                   "cedis": valida["warehouse"], "fecha_requerida": valida["required_date"]}
    return _CONTRATO.entrada_de_herramienta(HERRAMIENTA, normalizada, valida["requested_by"])


def _leer_json(flujo):
    """The JSON body read from a Lambda Payload stream, or None when it cannot be read or parsed."""
    try:
        datos = flujo.read() if flujo is not None else None
    except (AttributeError, ValueError, TypeError):
        return None
    if not isinstance(datos, (bytes, bytearray, str)):
        return None
    try:
        return json.loads(datos)
    except ValueError:
        return None


def _cuerpo(respuesta) -> dict:
    """The tools answer as a mapping: a FunctionError or an `error` answer raises a fixed ValueError."""
    if not isinstance(respuesta, dict) or "FunctionError" in respuesta:
        raise ValueError("the tools function raised a FunctionError or answered nothing")
    cuerpo = _leer_json(respuesta.get("Payload"))
    if not isinstance(cuerpo, dict) or "error" in cuerpo:
        raise ValueError("the tools function answered no valid proposal")
    return cuerpo


def invocar(aws, entrada, solicitante: str = SOLICITANTE) -> dict:
    """Starts the approval workflow through the deployed tools function's direct `proponer_orden_compra` payload and
    returns the pending proposal id and state. Raises ValueError on a Lambda FunctionError, an error answer, a
    missing or invalid `solicitud_id` (printable identifier only) or any state other than `PENDING_APPROVAL`;
    nothing here approves or rejects."""
    payload = _payload_de_la_sonda(entrada, solicitante)
    datos = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    respuesta = aws.lam.invoke(FunctionName=aws.herramientas, Payload=datos)
    cuerpo = _cuerpo(respuesta)
    solicitud_id = cuerpo.get("solicitud_id")
    if not isinstance(solicitud_id, str) or not _SOLICITUD_ID_RE.fullmatch(solicitud_id):
        raise ValueError("the tools function answered no valid solicitud_id")
    if cuerpo.get("estado") != "PENDING_APPROVAL":
        raise ValueError("the proposal is not PENDING_APPROVAL")
    return {"solicitud_id": solicitud_id, "estado": "PENDING_APPROVAL"}


def _ahora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main(argv=None) -> int:
    """The CLI: dry run by default (prints the plan, no AWS call); `--si` runs the probe and writes the record.
    Exit 0 on a started pending proposal, 2 on a refusal (no profile); a failed invoke raises."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--si", "--yes", action="store_true",
                        help="invoke the tools function (by default it only prints the plan)")
    parser.add_argument("--perfil", "--profile", help="AWS profile (default: S19_PERFIL)")
    parser.add_argument("--salida", "--output", default=str(SALIDA),
                        help="output JSON (default: semana-21/resultados/sonda_aprobacion.json)")
    args = parser.parse_args(argv)
    perfil = args.perfil or os.environ.get("S19_PERFIL")
    if not args.si:
        plan = {"simulacion": True, "solicitante": SOLICITANTE, "herramienta": HERRAMIENTA,
                "consultas": [SQL_SKUS, SQL_PENDIENTES, SQL_ALMACEN],
                "entrada": {"cantidad": CANTIDAD, "fecha_requerida": FECHA_REQUERIDA, "motivo": MOTIVO},
                "aprobacion": False, "perfil": perfil, "salida": args.salida}
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        print("Simulation: no AWS calls were made. Add --si to start the probe proposal.")
        return 0
    if not perfil:
        print("refused: --si needs --perfil or S19_PERFIL", file=sys.stderr)
        return 2
    aws = _aws_de(perfil)
    sku, cedis = elegir(aws.ejecutar_sql)
    entrada = entrada_de_la_sonda(sku, cedis)
    fecha_utc = _ahora()
    propuesta = invocar(aws, entrada)
    registro = {"fecha_utc": fecha_utc, "solicitud_id": propuesta["solicitud_id"], "estado": propuesta["estado"],
                "sku": sku, "cedis": cedis, "solicitante": SOLICITANTE}
    salida = Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(registro, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"probe: proposal {registro['solicitud_id']} {registro['estado']} for {sku} at CEDIS {cedis} "
          f"(no approval); wrote {salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
