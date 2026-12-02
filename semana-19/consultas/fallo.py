"""Week 20, activity 6 (H4, ADR 0018): the agent's on-failure destination. It marks the question `error` with a reason.

Lambda sends it the invocation record of an asynchronous agent event that failed (timeout, crash, import error) or
expired in the queue. The record carries the original event in full: the question, the claims and the user's access
token. This function reads only the question's id, the record's condition and whether the error says the task timed
out. It never logs, stores or returns anything else of the record.

The update is conditional on `estado = en_curso`: an answer already stored is never overwritten, and a second
delivery of the same record changes nothing.
"""
from __future__ import annotations

import logging
import os
import re
from typing import Any, Callable

log = logging.getLogger(__name__)

ID_CONSULTA = re.compile(r"\A[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z")   # api.py: uuid4
SIN_MARCAR = {"id_corto": None, "motivo": None, "marcada": False}


def _dict(valor: Any) -> dict:
    return valor if isinstance(valor, dict) else {}


def motivo_de(registro: dict) -> str:
    """`timeout` or `crash` for a function error, `vencida` for anything else (an event that expired in the queue)."""
    if _dict(registro.get("requestContext")).get("condition") != "RetriesExhausted":
        return "vencida"
    mensaje = _dict(registro.get("responsePayload")).get("errorMessage")
    return "timeout" if isinstance(mensaje, str) and "task timed out" in mensaje.lower() else "crash"


def marcar(registro: Any, *, actualizar: Callable[[str, str], bool]) -> dict:
    registro = _dict(registro)
    id_consulta = _dict(registro.get("requestPayload")).get("id")
    if not isinstance(id_consulta, str) or not ID_CONSULTA.match(id_consulta):
        log.warning("failure record without a valid question id: ignored")
        return dict(SIN_MARCAR)
    motivo = motivo_de(registro)
    marcada = bool(actualizar(id_consulta, motivo))
    log.info("question %s: %s (%s)", id_consulta[:8], motivo, "marked" if marcada else "already terminal")
    return {"id_corto": id_consulta[:8], "motivo": motivo, "marcada": marcada}


def handler_lambda(event: dict, context: Any) -> dict:
    import boto3
    from botocore.exceptions import ClientError

    tabla = boto3.resource("dynamodb").Table(os.environ["TABLA_CONSULTAS"])

    def actualizar(id_consulta: str, motivo: str) -> bool:
        try:
            tabla.update_item(Key={"id": id_consulta}, UpdateExpression="SET estado = :e, motivo = :m",
                              ConditionExpression="estado = :c",
                              ExpressionAttributeValues={":e": "error", ":m": motivo, ":c": "en_curso"})
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return False
            raise
        return True

    return marcar(event, actualizar=actualizar)
