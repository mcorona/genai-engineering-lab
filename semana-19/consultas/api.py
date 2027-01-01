"""Week 19, activity 6b: POST /consultas and GET /consultas/{id}, behind the HTTP API's JWT authorizer.

The authorizer has already checked the token and its scope. The question is stored with a hash of the subject (never the
token or the subject), the agent starts asynchronously, and the answer is 202. Only the owner reads the answer: another
subject gets the same 404 as a missing id, so ids cannot be probed. An answer past its retention date (`expira`) also reads
as a missing one.

Week 20, activity 6 (H4, ADR 0018): an `error` carries its reason (`motivo`), a fixed word the client may read. A question
still `en_curso` more than `vencimiento_s` after it was created can no longer be running, so it is read as `error` with
reason `vencida`. The read does not write: the on-failure destination makes the row terminal.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import uuid
from typing import Any, Callable

from agente import traza as T
from computo import transparency as TR

MAX_PREGUNTA = 1000
VIGENCIA_SEGUNDOS = 7 * 24 * 3600
CAMPOS_PUBLICOS = ("id", "estado", "respuesta")


def dueno_de(claims: dict) -> str:
    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub:
        raise PermissionError("el token no trae sujeto")
    return hashlib.sha256(sub.encode("utf-8")).hexdigest()


def _respuesta(status: int, cuerpo: dict) -> dict:
    return {"statusCode": status, "headers": {"content-type": "application/json"},
            "body": json.dumps(cuerpo, ensure_ascii=False)}


def _claims(event: dict) -> dict:
    return event["requestContext"]["authorizer"]["jwt"]["claims"]


def _token(event: dict) -> str | None:
    """The user's access token, already verified by the HTTP API's JWT authorizer. It goes to the agent in the
    asynchronous event (ADR 0007) for the gateway path; it is not stored in the table."""
    valor = (event.get("headers") or {}).get("authorization") or ""
    esquema_, _, token = valor.partition(" ")
    return token if esquema_.lower() == "bearer" and token else None


def _cuerpo(event: dict) -> Any:
    crudo = event.get("body") or ""
    if event.get("isBase64Encoded"):
        crudo = base64.b64decode(crudo).decode("utf-8")
    return json.loads(crudo)


def _evento_del_agente(id_consulta: str, claims: dict, pregunta: str, token: str | None, cabecera: str | None) -> dict:
    """The asynchronous event. Week 20, activity 7 (ADR 0019): `traza` carries this function's X-Ray context to the
    agent, only when the header parses; a malformed one is left out and the agent starts a trace of its own."""
    evento = {"id": id_consulta, "claims": claims, "pregunta": pregunta, "token": token}
    ctx = T.desde_cabecera_xray(cabecera)
    if ctx is not None:
        evento["traza"] = T.a_evento(ctx)
    return evento


def crear(event: dict, *, guardar: Callable, invocar: Callable, actualizar: Callable,
          ahora: Callable = time.time, nuevo_id: Callable = lambda: str(uuid.uuid4()),
          traza: Callable[[], str | None] = lambda: None) -> dict:
    try:
        claims = _claims(event)
        dueno = dueno_de(claims)
    except (KeyError, TypeError, PermissionError):
        return _respuesta(401, {"error": "no_autorizado"})
    try:
        cuerpo = _cuerpo(event)
    except (ValueError, UnicodeDecodeError):
        return _respuesta(400, {"error": "cuerpo_invalido"})
    pregunta = cuerpo.get("pregunta") if isinstance(cuerpo, dict) else None
    if not isinstance(pregunta, str) or not 1 <= len(pregunta.strip()) <= MAX_PREGUNTA:
        return _respuesta(400, {"error": "pregunta_invalida"})
    id_consulta = nuevo_id()
    marca = int(ahora())
    guardar({"id": id_consulta, "dueno": dueno, "estado": "en_curso", "creada": marca, "expira": marca + VIGENCIA_SEGUNDOS})
    try:
        invocar(_evento_del_agente(id_consulta, claims, pregunta.strip(), _token(event), traza()))
    except Exception:  # noqa: BLE001 — the start failed: the question ends as 'error', with no detail stored
        actualizar(id_consulta, "error", "arranque")
        return _respuesta(503, {"error": "no_disponible"})
    return _respuesta(202, {"id": id_consulta, "estado": "en_curso"})


def leer(event: dict, *, obtener: Callable, ahora: Callable = time.time, vencimiento_s: float | None = None) -> dict:
    try:
        dueno = dueno_de(_claims(event))
    except (KeyError, TypeError, PermissionError):
        return _respuesta(401, {"error": "no_autorizado"})
    id_consulta = (event.get("pathParameters") or {}).get("id") or ""
    item = obtener(id_consulta) if id_consulta else None
    momento = ahora()
    if not item or item.get("dueno") != dueno or _expirada(item, momento):
        return _respuesta(404, {"error": "no_encontrada"})
    return _respuesta(200, vista_publica(item, momento, vencimiento_s))


def _expirada(item: dict, ahora_s: float) -> bool:
    """Past its retention date. DynamoDB deletes the row later, in its own time, so the read checks the date itself.
    `crear` always writes `expira`; a row without it is not shown."""
    return float(item.get("expira") or 0) <= ahora_s


def vista_publica(item: dict, ahora_s: float, vencimiento_s: float | None) -> dict:
    """What the owner reads: the public fields, the reason of an error, and a question still `en_curso` after
    `vencimiento_s` read as `error` with reason `vencida` (ADR 0018 (c))."""
    publico = {k: item[k] for k in CAMPOS_PUBLICOS if k in item}
    if item.get("motivo"):
        publico["motivo"] = item["motivo"]
    if publico.get("estado") == "en_curso" and _vencida(item, ahora_s, vencimiento_s):
        publico.update({"estado": "error", "motivo": "vencida"})
    publico["decisiones"] = json.loads(item.get("decisiones_json") or "[]")
    # The answer's keys (clave, sql, valor): what week 13's verifier checks (activity 7, comparison).
    publico["resultados"] = json.loads(item.get("resultados_json") or "[]")
    # Week 27, activity 3: old rows without a valid mark keep working; new answers expose their provenance.
    marca = TR.decode(item.get("generated_by_json"))
    if marca is not None:
        publico["generated_by"] = marca
    return publico


def _vencida(item: dict, ahora_s: float, vencimiento_s: float | None) -> bool:
    return vencimiento_s is not None and ahora_s - float(item["creada"]) > vencimiento_s   # crear always writes it


def manejar(event: dict, *, guardar: Callable, obtener: Callable, invocar: Callable, actualizar: Callable,
            ahora: Callable = time.time, nuevo_id: Callable = lambda: str(uuid.uuid4()),
            vencimiento_s: float | None = None, traza: Callable[[], str | None] = lambda: None) -> dict:
    ruta = event.get("routeKey")
    if ruta == "POST /consultas":
        return crear(event, guardar=guardar, invocar=invocar, actualizar=actualizar, ahora=ahora, nuevo_id=nuevo_id,
                     traza=traza)
    if ruta == "GET /consultas/{id}":
        return leer(event, obtener=obtener, ahora=ahora, vencimiento_s=vencimiento_s)
    return _respuesta(404, {"error": "ruta_desconocida"})


def handler_lambda(event: dict, context: Any) -> dict:
    import boto3

    tabla = boto3.resource("dynamodb").Table(os.environ["TABLA_CONSULTAS"])
    lam = boto3.client("lambda")
    agente = os.environ["FUNCION_AGENTE"]

    def guardar(item: dict) -> None:
        tabla.put_item(Item=item)

    def obtener(id_consulta: str):
        return tabla.get_item(Key={"id": id_consulta}).get("Item")

    def invocar(payload: dict) -> None:
        lam.invoke(FunctionName=agente, InvocationType="Event", Payload=json.dumps(payload).encode("utf-8"))

    def actualizar(id_consulta: str, estado: str, motivo: str) -> None:
        tabla.update_item(Key={"id": id_consulta}, UpdateExpression="SET estado = :e, motivo = :m",
                          ExpressionAttributeValues={":e": estado, ":m": motivo})

    return manejar(event, guardar=guardar, obtener=obtener, invocar=invocar, actualizar=actualizar,
                   vencimiento_s=float(os.environ["VENCIMIENTO_EN_CURSO_S"]),
                   traza=lambda: os.environ.get("_X_AMZN_TRACE_ID"))
