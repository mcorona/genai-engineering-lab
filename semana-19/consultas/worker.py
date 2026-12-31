"""Week 19, activity 6b: the agent Lambda's entry point. Runs the agent (agente.handler) for one question and stores the
answer in the table of consultas. A failure stores only the state 'error' and its reason in the table. For operators, the log gets the exception type and the trace
positions (file, line, function) only: never the exception message, the prompt or the answer.

Week 20, activity 6 (H4, ADR 0018): the loop gets a deadline (`max_segundos`), the lower of the configured one
(PLAZO_BUCLE_S) and what the invocation has left minus a margin (MARGEN_PLAZO_S: the longest step and the final
write). A loop stopped by that deadline ends as `error` with reason `tiempo`, never as a partial answer. A caught
exception ends as `error` with reason `crash`. What the worker cannot catch (the timeout itself, a crash of the
runtime) goes to the on-failure destination, `consultas/fallo.py`.

The forced failure (S19_FORZAR_FALLO) exists for the activity 6 live test only: it makes the invocation time out or
crash before the agent is built, so no model is called. It is honored only with S19_PERFIL=lab; anywhere else it is a
configuration error, and the CDK app refuses to synthesize it outside the lab profile.
"""
from __future__ import annotations

import json
import logging
import os
import time
import traceback
from typing import Any, Callable, Mapping

from computo import transparency as TR

log = logging.getLogger(__name__)

FALLAS_FORZADAS = ("timeout", "crash")


def plazo_del_bucle(plazo_s: float, restante_s: float, margen_s: float) -> float:
    """Seconds the loop may run: the configured deadline, or less if the invocation has less time left."""
    return max(0.0, min(float(plazo_s), restante_s - margen_s))


def falla_forzada(entorno: Mapping[str, str]) -> str | None:
    valor = entorno.get("S19_FORZAR_FALLO")
    if not valor:
        return None
    if entorno.get("S19_PERFIL") != "lab":
        raise RuntimeError("S19_FORZAR_FALLO exists only in the lab profile")
    if valor not in FALLAS_FORZADAS:
        raise RuntimeError(f"unknown S19_FORZAR_FALLO: {valor}")
    return valor


def _error(motivo: str) -> dict:
    return {"estado": "error", "motivo": motivo, "respuesta": "", "decisiones_json": "[]", "resultados_json": "[]"}


def procesar(event: dict, *, correr: Callable, actualizar: Callable, plazo_s: float | None = None) -> dict:
    id_consulta = event["id"]
    if plazo_s is not None and plazo_s <= 0:
        campos = _error("tiempo")
    else:
        campos = _correr(id_consulta, event, correr, plazo_s)
    actualizar(id_consulta, campos)
    return {"id": id_consulta, "estado": campos["estado"]}


def _correr(id_consulta: str, event: dict, correr: Callable, plazo_s: float | None) -> dict:
    try:
        res = correr({"id": id_consulta, "claims": event["claims"], "pregunta": event["pregunta"],
                      "token": event.get("token"), "max_segundos": plazo_s, "traza": event.get("traza")})
    except Exception as error:  # noqa: BLE001 — every failure ends as 'error'
        posiciones = [f"{f.filename}:{f.lineno}:{f.name}" for f in traceback.extract_tb(error.__traceback__)]
        log.error("consulta %s fallida: %s en %s", id_consulta, type(error).__name__, " > ".join(posiciones[-6:]))
        return _error("crash")
    if res.get("estado") == "limite_alcanzado" and res.get("motivo") == "max_segundos":
        return _error("tiempo")
    campos = {"estado": str(res["estado"]), "motivo": "", "respuesta": str(res.get("respuesta") or ""),
              "decisiones_json": json.dumps(res.get("decisiones") or [], ensure_ascii=False, default=str),
              "resultados_json": json.dumps(res.get("resultados") or [], ensure_ascii=False, default=str)}
    if TR.valid_marker(res.get("generated_by")):
        campos["generated_by_json"] = json.dumps(res["generated_by"], ensure_ascii=False, sort_keys=True)
    return campos


def _fallar(falla: str, context: Any) -> None:
    """The live test's forced failure, before the agent is built (no model call)."""
    if falla == "crash":
        os._exit(1)                      # the runtime exits: Lambda reports an unhandled function error
    else:
        time.sleep(context.get_remaining_time_in_millis() / 1000 + 5)   # past the timeout


def handler_lambda(event: dict, context: Any) -> dict:
    import boto3

    falla = falla_forzada(os.environ)
    if falla:
        _fallar(falla, context)

    from agente import handler as agente_handler

    tabla = boto3.resource("dynamodb").Table(os.environ["TABLA_CONSULTAS"])
    plazo = plazo_del_bucle(float(os.environ["PLAZO_BUCLE_S"]), context.get_remaining_time_in_millis() / 1000,
                            float(os.environ["MARGEN_PLAZO_S"]))

    def actualizar(id_consulta: str, campos: dict) -> None:
        expresion = "SET estado = :e, motivo = :m, respuesta = :r, decisiones_json = :d, resultados_json = :s"
        valores = {":e": campos["estado"], ":m": campos["motivo"], ":r": campos["respuesta"],
                   ":d": campos["decisiones_json"], ":s": campos["resultados_json"]}
        if "generated_by_json" in campos:
            expresion += ", generated_by_json = :g"
            valores[":g"] = campos["generated_by_json"]
        tabla.update_item(Key={"id": id_consulta}, UpdateExpression=expresion, ExpressionAttributeValues=valores)

    return procesar(event, correr=lambda ev: agente_handler.handler(ev, context), actualizar=actualizar, plazo_s=plazo)
