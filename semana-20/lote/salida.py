"""Week 20, activity 5, step 2 (ADR 0016): an answer, parsed to the dictionary schema, joined to its record by
recordId, $0.

The batch output (one JSONL line per record, order not kept) and the on-demand output (on_demand.py writes the same
line shape) go through the same functions. A line holds the record's modelInput and either modelOutput (the Converse
response body) or error. An answer that does not parse to the schema is a failure with its reason; it is kept, never
dropped. A JSON object inside a code fence is accepted and noted (con_cerco).
"""
from __future__ import annotations

import json
import re

CLAVES = {"tabla", "columna", "idioma", "descripcion", "unidad_formato", "reglas", "pii", "confianza", "nota_confianza"}
CONFIANZAS = {"alta", "media", "baja"}
_CERCO = re.compile(r"^\s*```(?:json)?\s*\n(.*)\n\s*```\s*$", re.S)
_CORREO = re.compile(r"([\w.+-]+)@([\w-]+\.[\w.]+)")   # the week 20 hygiene test's email shape


def sin_forma_de_correo(texto: str) -> str:
    """An email shape in the model's text (a format example of an address) is written with (at), the facts'
    mask (hechos.py), before the text is stored: the repository keeps no email shapes. The JSON stays valid."""
    return _CORREO.sub(r"\1(at)\2", texto)


class Falla(Exception):
    def __init__(self, motivo: str, detalle: str):
        super().__init__(f"{motivo}: {detalle}")
        self.motivo, self.detalle = motivo, detalle


def _es_texto(v) -> bool:
    return isinstance(v, str) and v.strip() != ""


def validar(cuerpo, registro: dict) -> None:
    if not isinstance(cuerpo, dict) or set(cuerpo) != CLAVES:
        raise Falla("esquema", f"keys {sorted(cuerpo) if isinstance(cuerpo, dict) else type(cuerpo).__name__}")
    errores = []
    if not _es_texto(cuerpo["tabla"]) or not (cuerpo["columna"] is None or _es_texto(cuerpo["columna"])):
        errores.append("tabla/columna")
    if cuerpo["idioma"] not in ("es", "en"):
        errores.append("idioma")
    if not _es_texto(cuerpo["descripcion"]) or not _es_texto(cuerpo["nota_confianza"]):
        errores.append("descripcion/nota_confianza")
    if not (cuerpo["unidad_formato"] is None or isinstance(cuerpo["unidad_formato"], str)):
        errores.append("unidad_formato")
    if not isinstance(cuerpo["reglas"], list) or not all(_es_texto(r) for r in cuerpo["reglas"]):
        errores.append("reglas")
    if not isinstance(cuerpo["pii"], bool):
        errores.append("pii")
    if cuerpo["confianza"] not in CONFIANZAS:
        errores.append("confianza")
    if errores:
        raise Falla("esquema", ", ".join(errores))
    eco = (cuerpo["tabla"], cuerpo["columna"], cuerpo["idioma"])
    if eco != (registro["tabla"], registro["columna"], registro["idioma"]):
        raise Falla("eco", f"{eco} for {registro['clave']}")


def parsear(texto: str, registro: dict) -> tuple[dict, bool]:
    cerco = _CERCO.match(texto)
    crudo = cerco.group(1) if cerco else texto
    try:
        cuerpo = json.loads(crudo)
    except json.JSONDecodeError as e:
        raise Falla("json_invalido", str(e)) from None
    validar(cuerpo, registro)
    return cuerpo, bool(cerco)


def _texto_de(salida: dict) -> str:
    bloques = salida.get("output", {}).get("message", {}).get("content", [])
    return "".join(b.get("text", "") for b in bloques)


def resultado(registro: dict, linea: dict) -> dict:
    base = {"recordId": registro["recordId"], "clave": registro["clave"], "entrada": None, "con_cerco": False,
            "texto": None, "falla": None, "tokens_entrada": 0, "tokens_salida": 0}
    if "error" in linea:
        e = linea["error"]
        return {**base, "falla": {"motivo": "error_del_modelo",
                                  "detalle": f"{e.get('errorCode')}: {e.get('errorMessage')}"}}
    salida = linea["modelOutput"]
    uso = salida.get("usage", {})
    base |= {"texto": _texto_de(salida), "tokens_entrada": uso.get("inputTokens", 0),
             "tokens_salida": uso.get("outputTokens", 0)}
    if salida.get("stopReason") == "max_tokens":
        return {**base, "falla": {"motivo": "max_tokens", "detalle": "the answer was cut"}}
    try:
        cuerpo, cerco = parsear(base["texto"], registro)
    except Falla as f:
        return {**base, "falla": {"motivo": f.motivo, "detalle": f.detalle}}
    return {**base, "entrada": cuerpo, "con_cerco": cerco}


def unir(registros: list[dict], lineas: list[dict]) -> dict:
    """Each record's result, in the records' order, whatever the output's order; missing and foreign ids reported."""
    por_id = {}
    for l in lineas:
        por_id.setdefault(l["recordId"], l)
    ids = {r["recordId"] for r in registros}
    resultados = []
    for r in registros:
        if r["recordId"] in por_id:
            resultados.append(resultado(r, por_id[r["recordId"]]))
        else:
            resultados.append({"recordId": r["recordId"], "clave": r["clave"], "entrada": None, "con_cerco": False,
                               "texto": None, "falla": {"motivo": "ausente", "detalle": "no output line"},
                               "tokens_entrada": 0, "tokens_salida": 0})
    return {"resultados": resultados, "fallas": sum(x["falla"] is not None for x in resultados),
            "ajenos": sorted(set(por_id) - ids)}


def manifest(texto: str) -> dict:
    m = json.loads(texto)
    return {"total": m["totalRecordCount"], "procesados": m["processedRecordCount"], "exitosos": m["successRecordCount"],
            "errores": m["errorRecordCount"], "tokens_entrada": m["inputTokenCount"], "tokens_salida": m["outputTokenCount"]}
