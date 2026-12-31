"""Week 19, activity 6: the approval step's Lambdas (the task token never reaches a log or a response, ADR 0011).

registrar: receives the task token from Step Functions (waitForTaskToken) after the pending order was written, and
  stores it in DynamoDB (encrypted with the stack key, with a TTL) with what the decision is checked against: the
  order id, its required level (computed by the database) and the requester. It returns only the request id.
aprobar: the approver's call (POST /aprobaciones/{id}, body {"decision": "aprobar"|"rechazar", "motivo": str}).
  The approver's identity and level come from the token claims the authorizer verified, never from the body:
    - the requester cannot decide their own order (separation of duties);
    - approving needs a level at least the order's required level (the database checks it again);
    - rejecting needs a reason (the policy records it); any approval level may reject.
  The decision goes to Step Functions with SendTaskSuccess (approval and rejection alike: the workflow's next state
  writes it), then the row is deleted. Clients are injected; the deployed ones are built in the handler.
ver: what the approver reads before deciding (GET /aprobaciones/{id}, week 26): the product, the quantity, the amount, the
  reason, the CEDIS and the dates, as they were stored. Until then no route showed them. Only somebody who could decide
  reads it, never the requester through this route, and the answer never carries the task token or the requester.
"""
from __future__ import annotations

import json
import os
import time

try:  # package import in the repository; top-level module in the approval Lambda's asset
    from . import transparency as TR
except ImportError:  # pragma: no cover - exercised only in the deployed layout
    import transparency as TR

TTL_SEGUNDOS = 24 * 3600      # the wait of the state machine is shorter than this (see the stack)
RANGO = {"comprador": 1, "gerente": 2, "director": 3}   # computo/tokens.py and po_level_rank in the database
CLAIM_NIVEL = "nivel_aprobacion"
# Step Functions errors for a token that was already used or whose wait ended (botocore names the exception classes so).
TOKEN_YA_USADO = frozenset({"TaskTimedOut", "TaskDoesNotExist", "InvalidToken"})
RUTA_VER = "GET /aprobaciones/{id}"
CAMPOS_PROPUESTA = ("sku", "cantidad", "motivo", "cedis", "fecha_requerida")


def _propuesta(orden: dict) -> dict:
    """What the approver will see. An order that nobody could see never waits for approval."""
    propuesta = orden.get("propuesta")
    if not isinstance(propuesta, dict) or not isinstance(orden.get("monto"), str) or set(CAMPOS_PROPUESTA) - set(propuesta):
        raise ValueError("falta lo que el aprobador tiene que ver")
    vista = {campo: propuesta[campo] for campo in CAMPOS_PROPUESTA}
    if "generated_by" in propuesta:
        if not TR.valid_marker(propuesta["generated_by"]):
            raise ValueError("generated_by inválido")
        vista["generated_by"] = propuesta["generated_by"]
    return vista


def registrar(evento: dict, tabla, ahora=time.time) -> dict:
    """evento = {"id", "token", "orden": {"po_id", "nivel_requerido", "monto", "propuesta"}, "solicitud": {"solicitante", ...}}.
    Returns {"id": ...}; the token is not returned."""
    if not isinstance(evento.get("id"), str) or not evento.get("token"):
        raise ValueError("falta el id o el token de tarea")
    orden, solicitud = evento.get("orden") or {}, evento.get("solicitud") or {}
    if not isinstance(orden.get("po_id"), int) or orden.get("nivel_requerido") not in RANGO \
            or not isinstance(solicitud.get("solicitante"), str) or not solicitud["solicitante"]:
        raise ValueError("faltan la orden pendiente o quien la pidió")
    tabla.put_item(Item={"id": evento["id"], "token": evento["token"], "expira": int(ahora()) + TTL_SEGUNDOS,
                         "estado": "pendiente", "po_id": orden["po_id"], "nivel_requerido": orden["nivel_requerido"],
                         "solicitante": solicitud["solicitante"], "monto": orden.get("monto"),
                         "propuesta_json": json.dumps(_propuesta(orden))})
    return {"id": evento["id"]}


def _fila_para(id_solicitud: str, tabla, *, aprobador: str, nivel: str | None, ahora) -> tuple[dict, None] | tuple[None, str]:
    """(the pending order, None) for somebody who can decide on it, or (None, the reason why not)."""
    if not aprobador or nivel not in RANGO:
        return None, "sin_nivel_de_aprobacion"
    fila = tabla.get_item(Key={"id": id_solicitud}).get("Item")
    if not fila or int(fila.get("expira", 0)) < int(ahora()):
        return None, "no_encontrada"
    if fila.get("solicitante") == aprobador:
        return None, "misma_persona"
    return fila, None


def _tiene_detalle(fila: dict) -> bool:
    """False for a row that the version before week 26 stored: nobody can see that order, so nobody can approve it."""
    return bool(fila.get("monto") and fila.get("propuesta_json"))


def ver(id_solicitud: str, tabla, *, aprobador: str, nivel: str | None, ahora=time.time) -> dict:
    """The order, for the person who decides. Any approval level reads it, because any of them may reject it."""
    fila, negado = _fila_para(id_solicitud, tabla, aprobador=aprobador, nivel=nivel, ahora=ahora)
    if fila is None:
        return {"estado": negado}
    if not _tiene_detalle(fila):
        return {"estado": "orden_sin_detalle"}
    try:
        propuesta = _propuesta({"monto": fila["monto"], "propuesta": json.loads(fila["propuesta_json"])})
    except (TypeError, ValueError):
        return {"estado": "orden_sin_detalle"}
    return {"id": id_solicitud, "po_id": int(fila["po_id"]), "monto": fila["monto"], "nivel_requerido": fila["nivel_requerido"],
            "vence": int(fila["expira"]), "propuesta": propuesta}


def _validar_decision(decision: str, motivo) -> None:
    if decision not in ("aprobar", "rechazar"):
        raise ValueError("decision debe ser aprobar o rechazar")
    if decision == "rechazar" and not (isinstance(motivo, str) and 1 <= len(motivo.strip()) <= 200):
        raise ValueError("rechazar requiere un motivo de 1 a 200 caracteres")


def _impedimento_para_aprobar(fila: dict, nivel: str) -> dict | None:
    """Why this level cannot approve this order, or None. Rejecting does not ask this."""
    if RANGO[nivel] < RANGO.get(fila.get("nivel_requerido"), 99):
        return {"estado": "nivel_insuficiente", "nivel_requerido": fila.get("nivel_requerido")}
    return None if _tiene_detalle(fila) else {"estado": "orden_sin_detalle"}


def aprobar(id_solicitud: str, decision: str, tabla, sfn, *, aprobador: str, nivel: str | None, motivo=None,
            ahora=time.time) -> dict:
    """aprobador and nivel come from the verified token. Returns {"estado": ...}; a refusal sends nothing."""
    _validar_decision(decision, motivo)
    fila, negado = _fila_para(id_solicitud, tabla, aprobador=aprobador, nivel=nivel, ahora=ahora)
    if fila is None:
        return {"estado": negado}
    impedimento = _impedimento_para_aprobar(fila, nivel) if decision == "aprobar" else None
    if impedimento is not None:
        return impedimento
    salida = {"decision": decision, "decidido_por": aprobador, "nivel": nivel}
    if decision == "rechazar":
        salida["nota"] = motivo.strip()
    try:
        sfn.send_task_success(taskToken=fila["token"], output=json.dumps(salida, sort_keys=True))
    except Exception as error:  # noqa: BLE001 - only the "token no longer valid" errors are answered, the rest raise
        if type(error).__name__ not in TOKEN_YA_USADO:
            raise
        tabla.delete_item(Key={"id": id_solicitud})   # decided by someone else, or the wait ended
        return {"estado": "no_encontrada"}
    tabla.delete_item(Key={"id": id_solicitud})
    return {"estado": "aprobada" if decision == "aprobar" else "rechazada"}


ESTADO_HTTP = {"aprobada": 200, "rechazada": 200, "no_encontrada": 404, "sin_nivel_de_aprobacion": 403,
               "misma_persona": 403, "nivel_insuficiente": 403, "orden_sin_detalle": 409}


def handler_registrar(event, context):
    import boto3  # provided by the Lambda runtime
    tabla = boto3.resource("dynamodb").Table(os.environ["TABLA_TOKENS"])
    return registrar(event, tabla)


def _claims(event) -> dict:
    return (((event.get("requestContext") or {}).get("authorizer") or {}).get("jwt") or {}).get("claims") or {}


def _quien(event) -> dict:
    """Who calls and their level, from the verified token only."""
    claims = _claims(event)
    return {"aprobador": str(claims.get("sub") or ""), "nivel": claims.get(CLAIM_NIVEL)}


def _respuesta_de_ver(res: dict) -> dict:
    return {"statusCode": ESTADO_HTTP[res["estado"]] if "estado" in res else 200,
            "headers": {"content-type": "application/json; charset=utf-8"}, "body": json.dumps(res, ensure_ascii=False)}


def handler_aprobar(event, context, *, tabla=None, sfn=None):
    if tabla is None or sfn is None:
        import boto3
        tabla = boto3.resource("dynamodb").Table(os.environ["TABLA_TOKENS"])
        sfn = boto3.client("stepfunctions")
    quien = _quien(event)
    id_solicitud = (event.get("pathParameters") or {}).get("id", "")
    if event.get("routeKey") == RUTA_VER:
        return _respuesta_de_ver(ver(id_solicitud, tabla, **quien))
    try:
        cuerpo = json.loads(event.get("body") or "{}")
    except ValueError:
        return {"statusCode": 400, "body": json.dumps({"error": "cuerpo_invalido"})}
    cuerpo = cuerpo if isinstance(cuerpo, dict) else {}
    try:
        res = aprobar(id_solicitud, cuerpo.get("decision", ""), tabla, sfn, motivo=cuerpo.get("motivo"), **quien)
    except ValueError:
        return {"statusCode": 400, "body": json.dumps({"error": "decision_invalida"})}
    return {"statusCode": ESTADO_HTTP[res["estado"]], "body": json.dumps(res)}
