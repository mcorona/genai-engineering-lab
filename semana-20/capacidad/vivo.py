"""Week 20, activity 6, step 7: the live test of H1 (throttling), H4 (forced timeout) and H2 (two tasks). Simulation by default.

    .venv/bin/python semana-20/capacidad/vivo.py [fase]                                 the plan, no AWS call
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/capacidad/vivo.py rafaga --si     agent deployed with S19_FORZAR_FALLO=crash
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/capacidad/vivo.py timeout --si    agent deployed with S19_FORZAR_FALLO=timeout
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/capacidad/vivo.py h2 --si         agent deployed normally (KB_ID set)
    S19_PERFIL=semana19-lectura .venv/bin/python semana-20/capacidad/vivo.py evidencia --si   read-only, 15 min after h2
    S19_PERFIL=semana19-lectura .venv/bin/python semana-20/capacidad/vivo.py cifrado --si --desde 2026-12-05T20:00:00+00:00
    S19_PERFIL=semana19-lectura .venv/bin/python semana-20/capacidad/vivo.py costo --si --desde 2026-12-04

Phases, in order (Manuel's OK of 2026-12-02: about 0.19 USD expected, 0.44 bound, one Cost Explorer call):
- rafaga (H1): 3 x the burst of POST /consultas at once. The agent is deployed to crash before it is built, so no
  admitted question reaches the model (0 tokens). Expected: 429 above the burst, and every admitted question `error`
  with reason `crash`, written by the on-failure destination.
- timeout (H4): one question; the agent sleeps past its timeout before it is built (0 tokens). Expected: `error` with
  reason `timeout` before the GET safety net (vencimiento_en_curso_s).
- h2 (H2): the two tasks of TAREAS_H2 through the normal agent, with the model. Capped in code: TOPE_USD and
  TOPE_TOKENS over every h2 attempt in the folder, each task reserving the agent's own per-task limit.
- evidencia: read-only, with the operator: the stage's throttling against the profile, the guardrail's metrics
  (ApplyGuardrail calls and text units), the KMS events and the agent log's "knowledge base not available" lines in
  the h2 window. CloudTrail delivers within about 15 minutes, so it runs after that.
- cifrado (H10, H14), read-only: CloudTrail's creation events from the deploy's start (--desde) to the h2 run. Every
  project resource that takes a key must name the base key, the assets bucket the bootstrap's customer key; which
  functions have variables comes from the deployed templates (CloudTrail hides them). Free, and possible while
  CloudTrail keeps the events and CloudFormation the deleted stacks (90 days), also after the teardown.
- costo: one GetCostAndUsage call over the UTC days of the test, at least a day after the teardown. The ledger is
  written before the call, so a failed call also spends it. --desde (a UTC date) starts the window earlier, for an
  attempt that spent money without leaving a result; it may not leave out a day of the test. Manuel's OK covers
  MAX_LLAMADAS_CE calls: the first (2026-12-05) had no --desde and missed the first attempt's day.

A phase refuses to send anything unless the deployed agent is in that phase's mode (exigir_agente). What reaches the
repository is redacted (accounts, tokens, emails); KMS events are stored as counts, never IPs or identities.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
RAIZ = S20.parent
S19 = RAIZ / "semana-19"
for _ruta in (S19, RAIZ / "semana-17"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))
from agente import construccion as K  # noqa: E402
from agentes import comparar as C  # noqa: E402
from comun.redaccion import redactar  # noqa: E402

PERFILES = S19 / "spike" / "perfiles.json"
CACHE = S20 / "resultados" / "cache" / "crudo_eval.json"
SALIDA = S20 / "resultados" / "capacidad" / "vivo"
REGISTRO_CE = SALIDA / "cost_explorer.json"

FASES = ("rafaga", "timeout", "h2")
FALLA = {"rafaga": "crash", "timeout": "timeout", "h2": None}
TOPE_USD, TOPE_TOKENS = 0.30, 200_000          # the model, over every h2 attempt (only h2 calls the model)
RAFAGA_POR_BURST = 3
TAREAS_H2 = ("r05-es", "s06-en")                 # tareas_h2 over the cache run (the configuration in force)
HERRAMIENTA_H2 = "describir_esquema"
PREGUNTA_SIN_MODELO = "Live capacity test: this question never reaches the model."
SONDEO_S = 2.0
MARGEN_ESPERA_S = 30
MAX_LLAMADAS_CE = 2                  # Manuel's OKs: 2026-12-02 (the first) and 2026-12-06 (the window the first missed)
NAMESPACE_GUARDRAIL = "AWS/Bedrock/Guardrails"
DIMENSIONES_DE_OPERACION = {"Operation", "GuardrailContentSource"}
AVISO_KB = '"knowledge base not available"'      # agente/significados.py, its only log line
ESTIMACION = {"esperado_usd": 0.19, "cota_usd": 0.44, "fuente": "estimate presented 2026-12-02, Manuel's OK"}


def capacidad(perfil: str = "lab") -> dict:
    return json.loads(PERFILES.read_text(encoding="utf-8"))[perfil]["capacidad"]


# ---------------------------------------------------------------- what each phase requires of the deployed agent

def exigir_agente(variables: dict, fase: str) -> None:
    """Nothing is sent unless the deployed agent runs this phase's mode: the forced failure for the phases without
    the model, and the normal agent with its Knowledge Base for h2."""
    if fase not in FALLA:
        raise SystemExit(f"unknown phase: {fase}")
    esperada, actual = FALLA[fase], variables.get("S19_FORZAR_FALLO")
    if actual != esperada:
        raise SystemExit(f"the deployed agent has S19_FORZAR_FALLO={actual}; phase {fase} needs {esperada}: "
                         "redeploy computo; nothing is sent")
    if esperada and variables.get("S19_PERFIL") != "lab":
        raise SystemExit("a forced failure runs only with S19_PERFIL=lab; nothing is sent")
    if esperada is None and not (variables.get("KB_ID") and variables.get("KB_RESULTADOS")):
        raise SystemExit("the deployed agent has no KB_ID: H2 is not deployed; nothing is sent")


# ---------------------------------------------------------------- judging each phase

def juzgar_rafaga(codigos: list[int], finales: dict[str, dict], *, spans: int, segundos: float, limites: dict) -> dict:
    """The burst passes when the API throttled it (429), admitted no more than the bucket holds (its burst plus what
    refills while the burst lasts), and every admitted question ended `error`/`crash` with no agent span."""
    admitidas, rechazadas = codigos.count(202), codigos.count(429)
    otros = len(codigos) - admitidas - rechazadas
    maximas = limites["burst"] + math.ceil(limites["rate"] * segundos)
    crash = sum(1 for f in finales.values() if (f.get("estado"), f.get("motivo")) == ("error", "crash"))
    fallas = [nombre for nombre, falla in (
        ("sin_429", rechazadas == 0), ("otros_codigos", otros > 0), ("ninguna_admitida", admitidas == 0),
        ("admitidas_sobre_el_burst", admitidas > maximas),
        ("admitidas_no_terminaron_en_crash", crash != admitidas or len(finales) != admitidas),
        ("spans_del_agente", spans > 0)) if falla]
    return {"solicitudes": len(codigos), "admitidas": admitidas, "rechazadas_429": rechazadas, "otros": otros,
            "admitidas_maximas": maximas, "terminales_crash": crash, "spans_del_agente": spans,
            "segundos_de_la_rafaga": round(segundos, 3), "fallas": fallas, "ok": not fallas}


def juzgar_timeout(final: dict, *, spans: int, latencia_s: float, vencimiento_s: float) -> dict:
    """The forced timeout passes when the on-failure destination wrote `error`/`timeout` before the GET safety net
    would have answered `vencida`, with no agent span."""
    fallas = [nombre for nombre, falla in (
        ("no_termino_por_timeout", (final.get("estado"), final.get("motivo")) != ("error", "timeout")),
        ("despues_del_vencimiento", latencia_s > vencimiento_s), ("spans_del_agente", spans > 0)) if falla]
    return {"estado": final.get("estado"), "motivo": final.get("motivo"), "latencia_s": round(latencia_s, 2),
            "vencimiento_s": vencimiento_s, "spans_del_agente": spans, "fallas": fallas, "ok": not fallas}


def _herramientas(fila: dict) -> list[str]:
    return [h.get("gen_ai.tool.name") for h in fila.get("spans_herramientas") or []]


def tareas_h2(crudo: dict) -> tuple[str, ...]:
    """The rule for H2's tasks: per language, the cheapest `respondida` task of the cache run that called
    describir_esquema. Spanish first."""
    elegidas = {}
    for f in sorted(crudo["filas"], key=lambda f: f.get("costo_usd") or 0.0):
        idioma = f["id_tarea"].rsplit("-", 1)[1]
        if f.get("estado") == "respondida" and HERRAMIENTA_H2 in _herramientas(f) and idioma not in elegidas:
            elegidas[idioma] = f["id_tarea"]
    return tuple(elegidas[i] for i in ("es", "en") if i in elegidas)


def juzgar_h2(filas: list[dict], evidencia: dict | None) -> dict:
    """H2 passes when each task ran and called describir_esquema, the guardrail checked passages (pasajes_revisados over
    its metrics), and the agent never logged the Knowledge Base as unavailable."""
    if evidencia is None:
        return {"fallas": ["sin_evidencia"], "ok": False}
    corridas = [f for f in filas if f.get("estado") != "no_corrida"]
    fallas = [nombre for nombre, falla in (
        ("tareas_sin_correr", len(corridas) != len(filas)),
        ("sin_describir_esquema", any(HERRAMIENTA_H2 not in _herramientas(f) for f in corridas)),
        ("sin_apply_guardrail", evidencia.get("apply_guardrail", 0) <= 0),
        ("kb_no_disponible", evidencia.get("kb_no_disponible", 0) > 0)) if falla]
    return {"tareas": [{"id": f["id_tarea"], "estado": f.get("estado"), "costo_usd": f.get("costo_usd"),
                        "describir_esquema": _herramientas(f).count(HERRAMIENTA_H2)} for f in filas],
            "evidencia": evidencia, "fallas": fallas, "ok": not fallas}


def exigir_acceso(acceso: list[dict]) -> list[dict]:
    """No task is sent unless the request without a token got 401 and the analyst's token got 403 on approvals."""
    if not acceso or not all(c["ok"] for c in acceso):
        raise SystemExit("the access checks did not return 401 and 403: no task is sent")
    return acceso


def tope_h2(carpeta: Path = SALIDA) -> C.Tope:
    """The model's cap minus what earlier h2 attempts spent (the current file and the discarded ones)."""
    t = C.Tope(usd=TOPE_USD, tokens=TOPE_TOKENS)
    for archivo in sorted(carpeta.glob("h2*.json")):
        g = json.loads(archivo.read_text(encoding="utf-8"))["gasto"]
        t.sumar(g["usd"], g["tokens"])
    return t


# ---------------------------------------------------------------- read-only evidence

def throttling_de(etapa: dict, perfil: dict) -> dict:
    """The deployed stage's throttling per route (the default route from DefaultRouteSettings), against the profile."""
    rutas = {r: etapa.get("RouteSettings", {}).get(r, {}) for r in perfil if r != "$default"}
    rutas["$default"] = etapa.get("DefaultRouteSettings", {})
    desplegado = {r: {"rate": v.get("ThrottlingRateLimit"), "burst": v.get("ThrottlingBurstLimit")} for r, v in rutas.items()}
    return {"desplegado": desplegado, "perfil": perfil, "coincide": desplegado == perfil}


def _origen(evento: dict) -> str:
    identidad = evento.get("userIdentity") or {}
    if identidad.get("invokedBy"):
        return identidad["invokedBy"]
    emisor = ((identidad.get("sessionContext") or {}).get("sessionIssuer") or {}).get("userName")
    return f"rol:{emisor}" if emisor else str(identidad.get("type", "desconocido"))


def contar_kms(eventos: list[dict]) -> dict:
    """KMS events of the window as counts per event and origin: a service principal, or the role's name."""
    cuentas: dict[str, int] = {}
    for e in eventos:
        detalle = json.loads(e["CloudTrailEvent"])
        clave = f"{detalle['eventName']} {_origen(detalle)}"
        cuentas[clave] = cuentas.get(clave, 0) + 1
    return {"total": len(eventos), "por_evento_y_origen": dict(sorted(cuentas.items()))}


def _de_la_operacion(dimensiones: list[dict]) -> bool:
    """An account-level set: CloudWatch publishes Operation and GuardrailContentSource without the guardrail's ARN
    (measured 2026-12-05). pasajes_revisados checks that this guardrail was the only one in the window."""
    nombres = {d["Name"] for d in dimensiones}
    return "Operation" in nombres and nombres <= DIMENSIONES_DE_OPERACION


def metricas_guardrail(metricas: list[dict], guardrail_id: str, cuentas: list[str]) -> list[dict]:
    """The guardrail's metric sums of the window: this guardrail's and the account's per operation, redacted."""
    propias = [m for m in metricas if _de_la_operacion(m["Dimensions"]) or any(
        d["Value"].endswith(f"/{guardrail_id}") or d["Value"] == guardrail_id for d in m["Dimensions"])]
    return redactar([{"metrica": m["MetricName"], "dimensiones": {d["Name"]: d["Value"] for d in m["Dimensions"]},
                      "suma": m["suma"]} for m in propias], cuentas)


def guardrail_de(salidas_ia: list[dict]) -> str:
    """The guardrail's ID from semana19-ia's outputs. Not from the agent's environment: it is encrypted with the
    stack's KMS key, and the read-only profile that gathers the evidence has no kms:Decrypt (nor should it)."""
    for salida in salidas_ia:
        if salida.get("OutputKey") == "IdGuardrail":
            return salida["OutputValue"]
    raise SystemExit("semana19-ia has no IdGuardrail output: the evidence is not written")


def _invocaciones(metricas: list[dict], **dimensiones) -> int:
    return int(sum(m["suma"] for m in metricas if m["metrica"] == "Invocations" and m["dimensiones"] == dimensiones))


def pasajes_revisados(metricas: list[dict], llamadas_modelo: int) -> dict:
    """The Knowledge Base passages the guardrail checked in the window. Converse's guardrail is counted under
    Operation=ApplyGuardrail too, once on Input and once on Output per model call (the live run of 2026-12-05: 10
    calls, 10 Output, 16 Input), so the passages, checked with source INPUT only, are Input minus the model calls.
    They count only when the window is consistent: the account's operation total equals this guardrail's (no other
    guardrail ran) and Output equals the model calls."""
    propio = int(sum(m["suma"] for m in metricas if m["metrica"] == "Invocations" and "GuardrailArn" in m["dimensiones"]))
    entrada = _invocaciones(metricas, Operation="ApplyGuardrail", GuardrailContentSource="Input")
    salida = _invocaciones(metricas, Operation="ApplyGuardrail", GuardrailContentSource="Output")
    fallas = [nombre for nombre, falla in (
        ("otro_guardrail_en_la_ventana", _invocaciones(metricas, Operation="ApplyGuardrail") != propio),
        ("salida_distinta_de_llamadas_al_modelo", salida != llamadas_modelo),
        ("sin_pasajes", entrada - llamadas_modelo <= 0)) if falla]
    return {"invocaciones": propio, "entrada": entrada, "salida": salida, "llamadas_modelo": llamadas_modelo,
            "pasajes": 0 if fallas else entrada - llamadas_modelo, "fallas": fallas}


# ---------------------------------------------------------------- H10 and H14 in the deployed account

ALIAS_BASE = "alias/semana19"                    # the base stack's key
ALIAS_BOOTSTRAP = "alias/cdk-s19-assets-key"     # desplegar.sh bootstraps with --bootstrap-customer-key (H14)
PREFIJO_ASSETS = "cdk-s19-assets-"
CUALQUIERA = "cualquiera"                        # a function without environment variables has nothing to encrypt
ETIQUETA_PILA, ETIQUETA_LOGICO = "aws:cloudformation:stack-id", "aws:cloudformation:logical-id"
EVENTOS_CIFRADO = ("CreateAlias", "CreateVectorBucket", "CreateStateMachine", "CreateDataSource",
                   "CreateFunction20150331", "UpdateFunctionConfiguration20150331v2", "CreateLogGroup",
                   "PutBucketEncryption")
REQUERIDOS = ("vectores", "maquina_de_estados", "origen_de_datos", "funcion", "grupo_de_logs")


def _id_de_llave(valor) -> str | None:
    return valor.rsplit("/", 1)[-1] if isinstance(valor, str) and valor else None


def _vectores(p: dict) -> tuple:
    c = p.get("encryptionConfiguration") or {}
    return "vectores", p.get("vectorBucketName"), c.get("kmsKeyArn") if c.get("sseType") == "aws:kms" else None


def _maquina(p: dict) -> tuple:
    c = p.get("encryptionConfiguration") or {}
    return "maquina_de_estados", p.get("name"), c.get("kmsKeyId") if c.get("type") == "CUSTOMER_MANAGED_KMS_KEY" else None


def _origen_de_datos(p: dict) -> tuple:
    """CloudTrail hides the data source's name, so it is named by its knowledge base."""
    return ("origen_de_datos", f"semana19 knowledge base {p.get('knowledgeBaseId')}",
            (p.get("serverSideEncryptionConfiguration") or {}).get("kmsKeyArn"))


def _funcion(p: dict) -> tuple:
    return "funcion", p.get("functionName"), p.get("kMSKeyArn")


def _funcion_cambiada(p: dict) -> tuple | None:
    """An update without `environment` leaves the variables as they were: nothing to judge."""
    return _funcion(p) if "environment" in p else None


def _grupo_de_logs(p: dict) -> tuple:
    return "grupo_de_logs", p.get("logGroupName"), p.get("kmsKeyId")


def _bucket(p: dict) -> tuple:
    regla = (p.get("ServerSideEncryptionConfiguration") or {}).get("Rule") or {}
    regla = regla[0] if isinstance(regla, list) and regla else regla
    por_omision = (regla.get("ApplyServerSideEncryptionByDefault") or {}) if isinstance(regla, dict) else {}
    return "bucket", p.get("bucketName"), (
        por_omision.get("KMSMasterKeyID") if por_omision.get("SSEAlgorithm") == "aws:kms" else None)


EXTRACTORES = {"CreateVectorBucket": _vectores, "CreateStateMachine": _maquina, "CreateDataSource": _origen_de_datos,
               "CreateFunction20150331": _funcion, "UpdateFunctionConfiguration20150331v2": _funcion_cambiada,
               "CreateLogGroup": _grupo_de_logs, "PutBucketEncryption": _bucket}


def _alias(eventos: list[dict], nombre: str) -> list[str | None]:
    return [_id_de_llave(e["requestParameters"].get("targetKeyId")) for e in eventos
            if e["eventName"] == "CreateAlias" and e["requestParameters"].get("aliasName") == nombre]


def _clase(valor, llaves: dict[str, str]) -> str:
    ident = _id_de_llave(valor)
    if ident is None:
        return "ninguna"
    return next((clase for clase, id_llave in llaves.items() if id_llave == ident), "otra")


def _esperada(tipo: str, nombre: str, variables: dict[str, bool]) -> str:
    if tipo == "funcion" and variables.get(nombre) is False:
        return CUALQUIERA
    return "bootstrap" if nombre.startswith(PREFIJO_ASSETS) else "base"


def _recurso(evento: dict, llaves: dict[str, str], variables: dict[str, bool]) -> dict | None:
    hallado = EXTRACTORES[evento["eventName"]](evento["requestParameters"]) if evento["eventName"] in EXTRACTORES else None
    if hallado is None:
        return None
    tipo, nombre, valor = hallado
    if not (isinstance(nombre, str) and ("semana19" in nombre or nombre.startswith(PREFIJO_ASSETS))):
        return None
    return {"tipo": tipo, "nombre": nombre, "llave": _clase(valor, llaves), "esperada": _esperada(tipo, nombre, variables)}


def juzgar_cifrado(eventos: list[dict], variables: dict[str, bool]) -> dict:
    """H10 and H14 in one deploy, from CloudTrail's creation events (requestParameters). Each project resource that
    takes a key must name its own: the base key (alias/semana19), or the bootstrap's customer key for the assets
    bucket. CloudTrail hides a function's variables, so `variables` (variables_por_funcion, from the deployed
    templates) says which have them; a function it does not name must carry the key. What is stored is the key's
    class (base, bootstrap, otra, ninguna), never its ID; denied events are counted, not judged."""
    validos = [e for e in eventos if not e.get("errorCode") and e.get("requestParameters")]
    alias = {"base": _alias(validos, ALIAS_BASE), "bootstrap": _alias(validos, ALIAS_BOOTSTRAP)}
    llaves = {clase: ids[0] for clase, ids in alias.items() if len(ids) == 1}
    recursos = [r for r in (_recurso(e, llaves, variables) for e in validos) if r]
    fuera = [r for r in recursos if r["esperada"] != CUALQUIERA and r["llave"] != r["esperada"]]
    fallas = _fallas_de_cifrado(alias, recursos, fuera)
    return {"recursos": recursos, "fuera_de_su_llave": fuera, "denegados": _denegados(eventos),
            "fallas": fallas, "ok": not fallas}


def _denegados(eventos: list[dict]) -> dict[str, int]:
    cuentas: dict[str, int] = {}
    for e in eventos:
        if e.get("errorCode"):
            cuentas[e["eventName"]] = cuentas.get(e["eventName"], 0) + 1
    return dict(sorted(cuentas.items()))


def _fallas_de_cifrado(alias: dict[str, list], recursos: list[dict], fuera: list[dict]) -> list[str]:
    tipos = {r["tipo"] for r in recursos}
    fallas = [f"alias_{clase}" for clase, ids in alias.items() if len(ids) != 1]
    fallas += [f"falta_{tipo}" for tipo in REQUERIDOS if tipo not in tipos]
    if not any(r["esperada"] == "bootstrap" for r in recursos):
        fallas.append("falta_bucket_de_assets")
    return fallas + (["fuera_de_su_llave"] if fuera else [])


def _creaciones_de_funcion(eventos: list[dict]) -> list[dict]:
    return [e["requestParameters"] for e in eventos
            if e["eventName"] == "CreateFunction20150331" and not e.get("errorCode") and e.get("requestParameters")]


def pilas_de_funciones(eventos: list[dict]) -> list[str]:
    """The stacks whose deployed templates say which functions have environment variables."""
    return sorted({(p.get("tags") or {}).get(ETIQUETA_PILA) for p in _creaciones_de_funcion(eventos)} - {None})


def variables_por_funcion(eventos: list[dict], plantillas: dict[str, dict]) -> dict[str, bool]:
    """Whether each created function has environment variables, from its stack's deployed template (CloudFormation
    keeps a deleted stack's template, read by its stack ID). A function whose template is missing is left out, so the
    judge requires the key of it."""
    variables = {}
    for p in _creaciones_de_funcion(eventos):
        etiquetas = p.get("tags") or {}
        recursos = (plantillas.get(etiquetas.get(ETIQUETA_PILA)) or {}).get("Resources", {})
        if etiquetas.get(ETIQUETA_LOGICO) in recursos:
            variables[p["functionName"]] = bool(recursos[etiquetas[ETIQUETA_LOGICO]].get("Properties", {}).get("Environment"))
    return variables


def ventana_cifrado(desde: str | None, filas_h2: list[dict]) -> tuple[datetime, datetime]:
    """From the deploy's start (ISO 8601 with its UTC offset, given by the operator) to 2 minutes after the last h2
    task: one deploy, so one base key and one bootstrap key."""
    try:
        inicio = datetime.fromisoformat(desde)
    except (TypeError, ValueError):
        raise SystemExit("cifrado needs --desde, the deploy's start in ISO 8601 with its UTC offset") from None
    fin = datetime.fromtimestamp(max(f["fin"] for f in filas_h2) + 120, timezone.utc)
    if inicio.tzinfo is None or inicio >= fin:
        raise SystemExit("--desde must carry its UTC offset and come before the h2 run")
    return inicio, fin


# ---------------------------------------------------------------- the plan, the files and Cost Explorer

def plan(cap: dict | None = None) -> dict:
    cap = cap or capacidad()
    post = cap["throttling"]["POST /consultas"]
    limite = K.politica_de_la_tarea({}).tarea
    return {"estimacion": ESTIMACION, "tope_modelo": {"usd": TOPE_USD, "tokens": TOPE_TOKENS},
            "fases": [
                {"fase": "rafaga", "agente": "S19_FORZAR_FALLO=crash", "solicitudes": RAFAGA_POR_BURST * post["burst"],
                 "limites": post, "tokens_modelo": 0},
                {"fase": "timeout", "agente": "S19_FORZAR_FALLO=timeout", "solicitudes": 1,
                 "vencimiento_s": cap["vencimiento_en_curso_s"], "tokens_modelo": 0},
                {"fase": "h2", "agente": "normal, KB_ID", "tareas": list(TAREAS_H2),
                 "tope_por_tarea": {"usd": limite.usd, "tokens": limite.tokens}},
                {"fase": "evidencia", "perfil": "semana19-lectura", "costo": "read-only"},
                {"fase": "cifrado", "perfil": "semana19-lectura", "costo": "read-only", "eventos": list(EVENTOS_CIFRADO)}],
            "cost_explorer": {"llamadas_maximas": MAX_LLAMADAS_CE, "registro": REGISTRO_CE.name}}


def escribir(nombre: str, datos, cuentas=(), carpeta: Path = SALIDA) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / nombre
    archivo.write_text(json.dumps(redactar(datos, cuentas), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                       encoding="utf-8")
    return archivo


def periodo(crudos: list[dict], desde: str | None = None) -> tuple[str, str]:
    """The UTC days of the test, End exclusive (Cost Explorer's TimePeriod). `desde` starts it earlier, never later."""
    dias = sorted({c["fecha_utc"] for c in crudos if c.get("fecha_utc")})
    if not dias:
        raise SystemExit("no live phase has run: nothing to ask Cost Explorer")
    fin = datetime.strptime(dias[-1], "%Y-%m-%d").date() + timedelta(days=1)
    if desde is None:
        return dias[0], fin.isoformat()
    try:
        valido = datetime.strptime(desde, "%Y-%m-%d").date().isoformat() == desde
    except ValueError:
        valido = False
    if not valido or desde > dias[0]:
        raise SystemExit(f"costo --desde must be a UTC date YYYY-MM-DD on or before {dias[0]}, the test's first day")
    return desde, fin.isoformat()


def costo(cliente, dias: tuple[str, str], registro: Path = REGISTRO_CE) -> dict:
    """The one GetCostAndUsage call: DAILY, UnblendedCost, by SERVICE and RECORD_TYPE (the model is not a tagged
    resource, so no tag filter). Recorded before it is made."""
    previas = json.loads(registro.read_text(encoding="utf-8")) if registro.exists() else []
    if len(previas) >= MAX_LLAMADAS_CE:
        raise SystemExit(f"Cost Explorer was already called {len(previas)} time(s); the OK covers {MAX_LLAMADAS_CE}")
    solicitud = {"TimePeriod": {"Start": dias[0], "End": dias[1]}, "Granularity": "DAILY", "Metrics": ["UnblendedCost"],
                 "GroupBy": [{"Type": "DIMENSION", "Key": "SERVICE"}, {"Type": "DIMENSION", "Key": "RECORD_TYPE"}]}
    registro.parent.mkdir(parents=True, exist_ok=True)
    registro.write_text(json.dumps(previas + [{"cuando_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                               "solicitud": solicitud}], indent=2) + "\n", encoding="utf-8")
    respuesta = cliente.get_cost_and_usage(**solicitud)
    filas = [{"dia": d["TimePeriod"]["Start"], "servicio": g["Keys"][0], "tipo": g["Keys"][1],
              "usd": float(g["Metrics"]["UnblendedCost"]["Amount"])}
             for d in respuesta["ResultsByTime"] for g in d.get("Groups", [])]
    uso = [f for f in filas if f["tipo"] == "Usage"]
    por_servicio: dict[str, float] = {}
    for f in uso:
        por_servicio[f["servicio"]] = round(por_servicio.get(f["servicio"], 0.0) + f["usd"], 6)
    return {"periodo": {"inicio": dias[0], "fin_exclusivo": dias[1]}, "filas": filas,
            "uso_usd": round(sum(f["usd"] for f in uso), 6), "por_servicio": por_servicio,
            "creditos_usd": round(sum(f["usd"] for f in filas if f["tipo"] == "Credit"), 6),
            "estimacion": ESTIMACION}


# ---------------------------------------------------------------- live (pragma: no cover)

def _hoy_utc() -> str:  # pragma: no cover
    return datetime.now(timezone.utc).date().isoformat()


def esperar(http, token: str, ids: list[str], limite_s: float, *, reloj=time.time, dormir=time.sleep) -> dict[str, dict]:
    """Polls each question until it leaves `en_curso` or the limit passes (GET is throttled at 8 per second)."""
    finales, inicio = {}, reloj()
    while len(finales) < len(ids) and reloj() - inicio < limite_s:
        for i in (i for i in ids if i not in finales):
            _, r = http("GET", f"/consultas/{i}", token, None)
            if r.get("estado") not in (None, "en_curso"):
                finales[i] = {"estado": r.get("estado"), "motivo": r.get("motivo")}
        dormir(SONDEO_S)
    return finales


def descartar_h2(carpeta: Path = SALIDA) -> Path | None:
    """A rerun keeps the previous h2 file as discarded; its spend still counts toward the cap (tope_h2)."""
    actual = carpeta / "h2.json"
    if not actual.exists():
        return None
    destino = carpeta / f"h2_descartada_{1 + len(list(carpeta.glob('h2_descartada_*.json')))}.json"
    actual.rename(destino)
    return destino


def sumas_guardrail(cw, guardrail_id: str, desde: datetime, hasta: datetime) -> list[dict]:
    """The guardrail's metrics in the window (ListMetrics, then one GetMetricStatistics per metric), with their sum."""
    metricas = [m for p in cw.get_paginator("list_metrics").paginate(Namespace=NAMESPACE_GUARDRAIL)
                for m in p["Metrics"] if _de_la_operacion(m["Dimensions"])
                or any(guardrail_id in d["Value"] for d in m["Dimensions"])]
    for m in metricas:
        datos = cw.get_metric_statistics(Namespace=NAMESPACE_GUARDRAIL, MetricName=m["MetricName"],
                                         Dimensions=m["Dimensions"], StartTime=desde, EndTime=hasta, Period=60,
                                         Statistics=["Sum"])["Datapoints"]
        m["suma"] = sum(d["Sum"] for d in datos)
    return metricas


def _agente(E, perfil: str, fase: str):  # pragma: no cover
    aws = E.AwsEval(perfil)
    exigir_agente(aws.lam.get_function_configuration(FunctionName=aws.computo["ArnAgente"])["Environment"]["Variables"],
                  fase)
    return aws


def correr_rafaga(E, perfil: str, cap: dict) -> Path:  # pragma: no cover
    aws = _agente(E, perfil, "rafaga")
    token, limites = aws.token("analista"), cap["throttling"]["POST /consultas"]
    n = RAFAGA_POR_BURST * limites["burst"]
    inicio = time.time()
    with ThreadPoolExecutor(n) as ex:
        respuestas = list(ex.map(lambda _: aws.http("POST", "/consultas", token, {"pregunta": PREGUNTA_SIN_MODELO}),
                                 range(n)))
    segundos = time.time() - inicio
    ids = [r["id"] for st, r in respuestas if st == 202]
    finales = esperar(aws.http, token, ids, cap["vencimiento_en_curso_s"] + MARGEN_ESPERA_S)
    spans = len(aws.spans_entre(inicio, time.time() + 5))
    r = juzgar_rafaga([st for st, _ in respuestas], finales, spans=spans, segundos=segundos, limites=limites)
    return escribir("rafaga.json", {"fecha_utc": _hoy_utc(), "gasto": {"usd": 0.0, "tokens": 0}, **r}, [aws.cuenta])


def correr_timeout(E, perfil: str, cap: dict) -> Path:  # pragma: no cover
    aws = _agente(E, perfil, "timeout")
    token = aws.token("analista")
    inicio = time.time()
    st, r = aws.http("POST", "/consultas", token, {"pregunta": PREGUNTA_SIN_MODELO})
    if st != 202:
        raise SystemExit(f"POST /consultas answered {st}; wait a minute for the bucket to refill and run again")
    final = esperar(aws.http, token, [r["id"]], cap["vencimiento_en_curso_s"] + MARGEN_ESPERA_S).get(r["id"], {"estado": "en_curso"})
    latencia = time.time() - inicio
    spans = len(aws.spans_entre(inicio, time.time() + 5))
    res = juzgar_timeout(final, spans=spans, latencia_s=latencia, vencimiento_s=cap["vencimiento_en_curso_s"])
    return escribir("timeout.json", {"fecha_utc": _hoy_utc(), "gasto": {"usd": 0.0, "tokens": 0}, **res}, [aws.cuenta])


def correr_h2(E, perfil: str) -> Path:  # pragma: no cover
    aws = _agente(E, perfil, "h2")
    tareas = [t for t in E.tareas_ci() if t["id"] in TAREAS_H2]
    esperados = aws.cargador_invoca({"modo": "esperados", "consultas": E.consultas_esperadas(tareas)})["esperados"]
    tareas = E.con_esperados(tareas, esperados)
    token = aws.token("analista")
    acceso = exigir_acceso(E.controles_de_acceso(aws.http, token))
    descartar_h2()
    tope = tope_h2()
    medir = lambda t: C.medir_api(t, "directo", token=token, http=aws.http, spans_entre=aws.spans_entre,  # noqa: E731
                                  largo_respuesta=E.LARGO_RESPUESTA)
    filas = E.correr(tareas, medir=medir, ejecutar_sql=aws.ejecutar_sql, reportes=aws.reportes, tope=tope)
    return escribir("h2.json", {"fecha_utc": _hoy_utc(), "acceso": acceso, "filas": filas, "gasto": E.gasto(filas),
                                "tope": {"usd": TOPE_USD, "tokens": TOPE_TOKENS}}, [aws.cuenta])


def correr_evidencia(perfil: str, cap: dict) -> Path:  # pragma: no cover
    import boto3
    s = boto3.Session(profile_name=perfil, region_name="us-east-1")
    cuenta = s.client("sts").get_caller_identity()["Account"]
    cfn = s.client("cloudformation")
    computo = {o["OutputKey"]: o["OutputValue"] for o in cfn.describe_stacks(StackName="semana19-computo")["Stacks"][0]["Outputs"]}
    api_id = computo["UrlApi"].split("//", 1)[1].split(".", 1)[0]
    etapa = s.client("apigatewayv2").get_stage(ApiId=api_id, StageName="$default")
    h2 = json.loads((SALIDA / "h2.json").read_text(encoding="utf-8"))
    corridas = [f for f in h2["filas"] if f.get("inicio") is not None]
    desde = datetime.fromtimestamp(min(f["inicio"] for f in corridas) - 60, timezone.utc)
    hasta = datetime.fromtimestamp(max(f["fin"] for f in corridas) + 120, timezone.utc)
    lam = s.client("lambda")
    conf = lam.get_function_configuration(FunctionName=computo["ArnAgente"])
    guardrail_id = guardrail_de(cfn.describe_stacks(StackName="semana19-ia")["Stacks"][0]["Outputs"])
    metricas = metricas_guardrail(sumas_guardrail(s.client("cloudwatch"), guardrail_id, desde, hasta), guardrail_id, [cuenta])
    eventos = [e for p in s.client("cloudtrail").get_paginator("lookup_events").paginate(
        LookupAttributes=[{"AttributeKey": "EventSource", "AttributeValue": "kms.amazonaws.com"}],
        StartTime=desde, EndTime=hasta) for e in p["Events"]]
    avisos = s.client("logs").filter_log_events(
        logGroupName=conf["LoggingConfig"]["LogGroup"], startTime=int(desde.timestamp() * 1000),
        endTime=int(hasta.timestamp() * 1000), filterPattern=AVISO_KB).get("events", [])
    desglose = pasajes_revisados(metricas, sum(len(f.get("spans_modelo") or []) for f in corridas))
    evidencia = {"apply_guardrail": desglose["pasajes"], "kb_no_disponible": len(avisos), "desglose_guardrail": desglose}
    return escribir("evidencia.json", {
        "fecha_utc": _hoy_utc(), "ventana_utc": [desde.isoformat(), hasta.isoformat()],
        "throttling": throttling_de(etapa, cap["throttling"]), "guardrail": metricas, "kms": contar_kms(eventos),
        "h2": juzgar_h2(h2["filas"], evidencia)}, [cuenta])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("fase", nargs="?", choices=(*FASES, "evidencia", "cifrado", "costo"))
    ap.add_argument("--si", "--yes", action="store_true", help="act (by default it only simulates)")
    ap.add_argument("--desde", "--since", help="cifrado: the deploy's start, ISO 8601 with its UTC offset; "
                                               "costo: the window's first UTC day, YYYY-MM-DD")
    a = ap.parse_args(argv)
    if not a.si or a.fase is None:
        print(json.dumps(plan(), ensure_ascii=False, indent=2))
        print("Simulation: no AWS calls were made. Name a phase and add --si (--yes) to act.")
        return 0
    return _actuar(a.fase, os.environ.get("S19_PERFIL", "manuel-admin"), a.desde)  # pragma: no cover


def correr_costo(perfil: str, desde: str | None) -> Path:  # pragma: no cover - live only
    import boto3
    crudos = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(SALIDA.glob("*.json")) if p != REGISTRO_CE]
    dias = periodo(crudos, desde)
    ce = boto3.Session(profile_name=perfil, region_name="us-east-1").client("ce")
    return escribir("costo.json", costo(ce, dias))


def _eval_aws():  # pragma: no cover - live only
    """Week 19's eval module through the baseline run's loader, with the default deploy's per-task limit (the one the
    agent runs) instead of the ceiling the loader sets."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("corrida20", S20 / "linea_base" / "corrida.py")
    corrida = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(corrida)
    E = corrida._eval_aws()
    os.environ.pop("PRESUPUESTO_TAREA", None)
    return E


def correr_cifrado(perfil: str, desde: str | None) -> Path:  # pragma: no cover - live only
    import boto3
    h2 = json.loads((SALIDA / "h2.json").read_text(encoding="utf-8"))
    inicio, fin = ventana_cifrado(desde, [f for f in h2["filas"] if f.get("fin") is not None])
    s = boto3.Session(profile_name=perfil, region_name="us-east-1")
    cuenta = s.client("sts").get_caller_identity()["Account"]
    paginas = s.client("cloudtrail").get_paginator("lookup_events")
    eventos = [json.loads(e["CloudTrailEvent"]) for nombre in EVENTOS_CIFRADO for p in paginas.paginate(
        LookupAttributes=[{"AttributeKey": "EventName", "AttributeValue": nombre}], StartTime=inicio, EndTime=fin)
        for e in p["Events"]]
    cfn = s.client("cloudformation")
    plantillas = {}
    for pila in pilas_de_funciones(eventos):
        cuerpo = cfn.get_template(StackName=pila, TemplateStage="Original")["TemplateBody"]
        plantillas[pila] = json.loads(cuerpo) if isinstance(cuerpo, str) else cuerpo
    return escribir("cifrado.json", {"fecha_utc": _hoy_utc(), "ventana_utc": [inicio.isoformat(), fin.isoformat()],
                                    "cifrado": juzgar_cifrado(eventos, variables_por_funcion(eventos, plantillas))},
                    [cuenta])


def _actuar(fase: str, perfil: str, desde: str | None = None) -> int:  # pragma: no cover - live only
    cap = capacidad()
    fases = {"evidencia": lambda: correr_evidencia(perfil, cap), "costo": lambda: correr_costo(perfil, desde),
             "cifrado": lambda: correr_cifrado(perfil, desde),
             "rafaga": lambda: correr_rafaga(_eval_aws(), perfil, cap),
             "timeout": lambda: correr_timeout(_eval_aws(), perfil, cap), "h2": lambda: correr_h2(_eval_aws(), perfil)}
    print(fases[fase]())
    return 0


if __name__ == "__main__":
    sys.exit(main())
