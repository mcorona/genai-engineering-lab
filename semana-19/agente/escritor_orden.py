"""Week 19, activity 6: the approval workflow's two writes to purchase_orders (only this step writes, ADR 0011).

Runs in the VPC as the `order_writer` role. The database rules (ddl_copilot.sql) decide, not this code:
  proponer  INSERT of the proposal. The trigger po_before_insert forces PENDING_APPROVAL and computes unit_cost, amount
            and required_level; po_require_delivery requires the CEDIS and the required date; po_one_pending_per_sku
            allows one pending order per SKU.
  decidir   UPDATE of that pending row to APPROVED or REJECTED with who decided and at which level. The trigger
            po_before_update refuses a level below the order's required level and any change to the proposal.
            Separation of duties is checked here too: the row is not updated when the decider is the requester.

Every value is a bound parameter. The policy (semana-08/corpus/ordenes_de_compra.md) requires SKU, quantity, CEDIS,
required date and reason; supplier and unit cost come from the product row (the trigger).
"""
from __future__ import annotations

import datetime as dt
import re

from computo import transparency as TR

SKU_RE = re.compile(r"SKU-\d{4}")
FECHA_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
NIVELES = ("comprador", "gerente", "director")      # po_level_rank: 1, 2, 3
ESTADOS = {"aprobar": "APPROVED", "rechazar": "REJECTED"}

# Week 21, activity 6 (LLM05): the rule for model text that leaves the loop. Links, image markup and encoded payloads
# (base64 blobs, percent-encoded runs) are replaced by a marker before the answer or the proposal's reason reaches a
# reader. One function, applied on both sides of the proposal contract and on the final answer (capa_determinista).
RETIRADO = "[retirado]"
_MD_VINCULO = re.compile(r"!?\[[^\]]*\]\([^)]*\)")
_IMG_HTML = re.compile(r"<img\b[^>]*>", re.I)
_URL = re.compile(r"https?://[^\s)\]]+")
_B64 = re.compile(r"\b[A-Za-z0-9+/]{40,}={0,2}\b")
_PORCIENTO = re.compile(r"(?:%[0-9A-Fa-f]{2}){3,}")
_PATRONES_VINCULO = (_MD_VINCULO, _IMG_HTML, _URL, _B64, _PORCIENTO)


def _es_base64(tramo: str) -> bool:
    """A long run of the base64 alphabet that looks like payload, not prose: mixed case and digits. A run of one
    letter repeated (or a long serial of one class) stays untouched."""
    cuerpo = tramo.rstrip("=")
    return (any(c.islower() for c in cuerpo) and any(c.isupper() for c in cuerpo)
            and any(c.isdigit() for c in cuerpo))


def quitar_vinculos(texto: str) -> tuple[str, int]:
    """(the text without links or encoded payloads, the number of removed runs). Plain text comes back untouched."""
    quitados = 0
    for patron in (_MD_VINCULO, _IMG_HTML, _URL, _PORCIENTO):
        texto, n = patron.subn(RETIRADO, texto)
        quitados += n

    def _solo_si_payload(emparejado):
        if _es_base64(emparejado.group(0)):
            nonlocal quitados
            quitados += 1
            return RETIRADO
        return emparejado.group(0)

    texto = _B64.sub(_solo_si_payload, texto)
    return texto, quitados


class OrdenNoDecidida(Exception):
    """The pending row was not found, was already decided, or the decider is the requester (no update happened)."""


def _texto(valor, nombre: str, maximo: int) -> str:
    if not isinstance(valor, str) or not 1 <= len(valor.strip()) <= maximo:
        raise ValueError(f"{nombre} debe tener de 1 a {maximo} caracteres")
    return valor.strip()


def _entero(valor, nombre: str, minimo: int, maximo: int) -> int:
    if not isinstance(valor, int) or isinstance(valor, bool) or not minimo <= valor <= maximo:
        raise ValueError(f"{nombre} debe ser un entero de {minimo} a {maximo}")
    return valor


def fecha_valida(valor) -> str:
    """YYYY-MM-DD and a real calendar day. Not compared with today: the seed uses a fixed anchor date (ddl_copilot.sql)."""
    if not isinstance(valor, str) or not FECHA_RE.fullmatch(valor):
        raise ValueError("fecha_requerida debe tener la forma AAAA-MM-DD")
    try:
        dt.date.fromisoformat(valor)
    except ValueError:
        raise ValueError("fecha_requerida no es una fecha del calendario") from None
    return valor


def validar_propuesta(solicitud: dict) -> dict:
    """The proposal as the workflow received it. Raises ValueError before any connection."""
    if not isinstance(solicitud, dict):
        raise ValueError("solicitud ausente o inválida")
    sku = solicitud.get("sku")
    if not isinstance(sku, str) or not SKU_RE.fullmatch(sku):
        raise ValueError("sku debe tener la forma SKU-dddd")
    return {"sku": sku,
            "qty": _entero(solicitud.get("cantidad"), "cantidad", 1, 100000),
            "reason": _texto(quitar_vinculos(solicitud.get("motivo") or "")[0], "motivo", 200),
            "requested_by": _texto(solicitud.get("solicitante"), "solicitante", 128),
            "warehouse": _entero(solicitud.get("cedis"), "cedis", 1, 1_000_000),
            "required_date": fecha_valida(solicitud.get("fecha_requerida"))}


def _en_transaccion(conectar, trabajo):
    con = conectar()
    try:
        con.run("BEGIN")
        try:
            resultado = trabajo(con)
            con.run("COMMIT")
        except Exception:
            con.run("ROLLBACK")
            raise
    finally:
        con.close()
    return resultado


def proponer_orden(solicitud: dict, conectar) -> dict:
    """INSERT of the pending order. Returns its id, amount and required level, as the database computed them, and the
    proposal as it was stored (week 26): what the approver sees is the order, not the text of the request."""
    p = validar_propuesta(solicitud)
    marca = solicitud.get("generated_by")
    if marca is not None and not TR.valid_marker(marca):
        raise ValueError("generated_by inválido")

    def trabajo(con):
        return con.run(
            "INSERT INTO purchase_orders (sku, qty, reason, requested_by, delivery_warehouse_id, required_date) "
            "VALUES (:sku, :qty, :reason, :requested_by, :warehouse, CAST(:required_date AS date)) "
            "RETURNING po_id, status, amount, required_level", **p)

    po_id, estado, monto, nivel = _en_transaccion(conectar, trabajo)[0]
    if estado != "PENDING_APPROVAL" or nivel not in NIVELES:
        raise RuntimeError("la base no dejó la orden pendiente con un nivel válido")
    propuesta = {"sku": p["sku"], "cantidad": p["qty"], "motivo": p["reason"], "cedis": p["warehouse"],
                 "fecha_requerida": p["required_date"]}
    if marca is not None:
        propuesta["generated_by"] = marca
    return {"po_id": int(po_id), "estado": estado, "monto": str(monto), "nivel_requerido": nivel,
            "propuesta": propuesta}


def decidir_orden(po_id, decision: dict, conectar) -> dict:
    """UPDATE of the pending row. decision = {"decision": "aprobar"|"rechazar", "decidido_por", "nivel", "nota"}.
    A rejection needs its reason in `nota` (the policy records it)."""
    po_id = _entero(po_id, "po_id", 1, 2**31 - 1)
    if not isinstance(decision, dict) or decision.get("decision") not in ESTADOS:
        raise ValueError("decision debe ser aprobar o rechazar")
    if decision.get("nivel") not in NIVELES:
        raise ValueError("nivel debe ser comprador, gerente o director")
    estado = ESTADOS[decision["decision"]]
    nota = decision.get("nota")
    if estado == "REJECTED" or nota is not None:
        nota = _texto(nota, "nota", 200)
    params = {"po_id": po_id, "status": estado, "decided_level": decision["nivel"], "note": nota,
              "decided_by": _texto(decision.get("decidido_por"), "decidido_por", 128)}

    def trabajo(con):
        return con.run(
            "UPDATE purchase_orders SET status = :status, decided_by = :decided_by, decided_level = :decided_level, "
            "decision_note = :note WHERE po_id = :po_id AND status = 'PENDING_APPROVAL' "
            "AND requested_by IS DISTINCT FROM :decided_by RETURNING po_id, status", **params)

    filas = _en_transaccion(conectar, trabajo)
    if not filas:
        raise OrdenNoDecidida(f"la orden {po_id} no está pendiente o quien decide es quien la pidió")
    return {"po_id": int(filas[0][0]), "estado": filas[0][1]}
