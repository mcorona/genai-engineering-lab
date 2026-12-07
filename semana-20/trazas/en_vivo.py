"""Week 20, activity 7, step 4: one trace per question, live (ADR 0019). Simulation by default.

    .venv/bin/python semana-20/trazas/en_vivo.py                                               the plan, no AWS call
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/trazas/en_vivo.py preguntas --si         the questions (model)
    S19_PERFIL=semana19-lectura .venv/bin/python semana-20/trazas/en_vivo.py trazas --si        read-only, the traces
    S19_PERFIL=semana19-lectura .venv/bin/python semana-20/trazas/en_vivo.py costo --si         one Cost Explorer call

Phases, in order (Manuel's OK of 2026-12-06: about 0.35 USD expected, 0.50 USD hard cap, model 0.20 USD and 150,000
tokens):
- preguntas: up to four questions through POST /consultas, one at a time. The `comprador` first proposes an order, so
  its trace runs API → agent → gateway → tools → Step Functions; then three `analista` questions. Before each one the
  tool checks every cap with the agent's own per-task limit reserved (cabe_otra): the model's USD and tokens over
  every attempt in the folder, and the whole run's projection, with the stack's clock from its oldest semana19 stack
  and its teardown still to pay. A question that does not fit is not sent; it is recorded with the reason.
- trazas, read-only: the traces of the questions' windows (GetTraceSummaries; Transaction Search indexes them), each
  retrieved from aws/spans in OTEL form (StartTraceRetrieval, ListRetrievedTraces), judged (one root, no orphans,
  every hop, no content) and measured (bytes per span, cold starts). The proposal's trace is kept as the example,
  redacted.
- costo: one GetCostAndUsage call, at least a day after the teardown. The ledger is written before the call.

Nothing is sent unless the deployed agent has TRAZAS_OTLP=on and the gateway path (exigir_agente). What reaches the
repository is redacted: accounts, ARNs' accounts, tokens, emails and user IDs.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
RAIZ = S20.parent
S19 = RAIZ / "semana-19"
for _ruta in (S19, RAIZ / "semana-17"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))
from agente import construccion as K  # noqa: E402
from comun.redaccion import redactar  # noqa: E402

Limite = K.Limite
SALIDA = S20 / "resultados" / "trazas"
REGISTRO_CE = SALIDA / "cost_explorer.json"

# The caps (Manuel's OK, 2026-12-06).
TOPE_USD, TOPE_TOKENS = 0.20, 150_000          # the model, over every attempt in the folder
TOPE_TOTAL_USD = 0.50                           # the whole run: stack, model, X-Ray and Cost Explorer
# The stack's cost per hour, measured in activity 6 (resultados/capacidad.md section 8): 0.918169 USD from Cost
# Explorer minus 0.08 USD of Haiku 4.5, over the 6.3 + 5.1 + 5 hours the stacks were up.
COSTO_PILA_USD_H = round((0.918169 - 0.08) / (6.3 + 5.1 + 5), 6)
# The last full teardown, 2026-12-05 (semana-19/resultados/tiempos_despliegue.jsonl): computo, datos, base, bootstrap,
# control. The stack keeps costing until it is gone.
DESMONTAJE_S = 2426 + 1442 + 33 + 32 + 64
MARGEN_H = 0.5                                   # reading the traces and the gateway stack's own teardown, unmeasured
COSTO_CE_USD = 0.01                              # one GetCostAndUsage request (resultados/linea_base.md)
MAX_LLAMADAS_CE = 1
ESTIMACION = {"esperado_usd": 0.35, "tope_usd": TOPE_TOTAL_USD, "fuente": "estimate presented 2026-12-06, Manuel's OK"}

PREGUNTAS_ANALISTA = ("s06-en", "r05-es", "c06-en")   # tasks with a known answer, cheapest first
MOTIVO_PROPUESTA = "Prueba de trazas de la actividad 7"
SALTOS = {  # hop -> what marks its span (name or resource): the plan's chain, API Gateway has no X-Ray for HTTP APIs
    "consultas": ("FuncionConsultas",),
    "agente": ("legadobridge", "FuncionAgente"),
    "gateway": ("semana19-gateway", "bedrock-agentcore"),
    "herramientas": ("FuncionHerramientas",),
    "step_functions": ("semana19-aprobacion", "AWS::StepFunctions", "states."),
}
LLAVES_DE_CONTENIDO = ("gen_ai.prompt", "gen_ai.completion", "gen_ai.input.messages", "gen_ai.output.messages",
                       "gen_ai.system_instructions", "gen_ai.tool.call.arguments", "gen_ai.tool.call.result")
UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.IGNORECASE)
ESPERA_RECUPERACION_S = 300
SONDEO_S = 5.0


# ---------------------------------------------------------------- what the deployed agent must be

def exigir_agente(variables: dict) -> None:
    """Traces on, the gateway path (path b of the plan), the Knowledge Base, and no forced failure."""
    faltas = []
    if variables.get("TRAZAS_OTLP") != "on":
        faltas.append("TRAZAS_OTLP is not on")
    if variables.get("CAMINO_HERRAMIENTAS") != "gateway" or not variables.get("GATEWAY_URL"):
        faltas.append("the tools path is not the gateway")
    if not (variables.get("KB_ID") and variables.get("KB_RESULTADOS")):
        faltas.append("no KB_ID")
    if variables.get("S19_FORZAR_FALLO"):
        faltas.append("a forced failure is deployed")
    if faltas:
        raise SystemExit("the deployed agent is not the traces' one (" + "; ".join(faltas) + "): redeploy computo; "
                         "nothing is sent")


# ---------------------------------------------------------------- the caps

def proyeccion(*, horas_pila: float, gastado_usd: float, limite: Limite) -> float:
    """What the run would cost if one more question spent its whole limit: the stack until it is torn down, the model
    so far plus that question, and the Cost Explorer call."""
    horas = horas_pila + MARGEN_H + DESMONTAJE_S / 3600
    return horas * COSTO_PILA_USD_H + gastado_usd + limite.usd + COSTO_CE_USD


def cabe_otra(*, horas_pila: float, gastado_usd: float, gastado_tokens: int, limite: Limite) -> str | None:
    """None if one more question fits every cap with its whole limit reserved; otherwise the cap it could pass."""
    if round(gastado_usd + limite.usd, 6) > TOPE_USD:
        return f"model USD: {gastado_usd:.6f} spent + {limite.usd} reserved > {TOPE_USD}"
    if gastado_tokens + limite.tokens > TOPE_TOKENS:
        return f"model tokens: {gastado_tokens} spent + {limite.tokens} reserved > {TOPE_TOKENS}"
    p = proyeccion(horas_pila=horas_pila, gastado_usd=gastado_usd, limite=limite)
    if p > TOPE_TOTAL_USD:
        return f"whole run: {p:.4f} USD projected > {TOPE_TOTAL_USD}"
    return None


def inicio_de_la_pila(pilas: list[dict]) -> datetime:
    """The stack's clock starts at its oldest semana19 stack (control is deployed first)."""
    propias = [p["CreationTime"] for p in pilas if p["StackName"].startswith("semana19-")]
    if not propias:
        raise SystemExit("no semana19 stack is deployed: nothing to measure; nothing is sent")
    return min(propias)


def _tokens(f: dict) -> int:
    return sum(int(f.get(k) or 0) for k in ("tokens_entrada", "tokens_salida", "tokens_cache_lectura",
                                             "tokens_cache_escritura"))


def gastado(carpeta: Path = SALIDA) -> tuple[float, int]:
    """The model's spend over every questions file in the folder, the discarded attempts included."""
    filas = [f for a in sorted(carpeta.glob("preguntas*.json"))
             for f in json.loads(a.read_text(encoding="utf-8"))["filas"]]
    return sum(float(f.get("costo_usd") or 0) for f in filas), sum(_tokens(f) for f in filas)


# ---------------------------------------------------------------- the questions

def _tarea_de_propuesta(sku: str, cedis: int) -> dict:
    texto = (f"Propón una orden de compra de 5 unidades del artículo {sku} para el CEDIS {cedis}, con fecha "
             f"requerida 2026-12-15 y motivo: {MOTIVO_PROPUESTA}. No hagas otra cosa.")
    return {"id": "propuesta", "tarea": texto, "estado_esperado": "respondida", "salida": {}}


def preguntas(*, sku: str, cedis: int, tareas: list[dict] | None = None) -> list[dict]:
    """The proposal first (it is the only one that reaches Step Functions), then the analyst's questions."""
    por_id = {t["id"]: t for t in (tareas if tareas is not None else _tareas_ci())}
    return [{"usuario": "comprador", "tarea": _tarea_de_propuesta(sku, cedis)},
            *({"usuario": "analista", "tarea": por_id[i]} for i in PREGUNTAS_ANALISTA)]


def _tareas_ci() -> list[dict]:
    """Week 13's CI tasks, both languages (eval/eval_aws.tareas_ci reads them with no AWS call)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("eval_aws_trazas", S19 / "eval" / "eval_aws.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.tareas_ci()


# ---------------------------------------------------------------- finding and judging the traces

def _segundos(valor) -> float:
    return valor.timestamp() if isinstance(valor, datetime) else float(valor)


def trazas_por_pregunta(filas: list[dict], resumenes: list[dict]) -> dict[str, list[str]]:
    """Each question's traces: those that reached the agent and started inside its window. The GET polls trace too,
    but never reach the agent."""
    salida: dict[str, list[str]] = {}
    for f in (f for f in filas if f.get("inicio") is not None):
        salida[f["id_tarea"]] = [
            r["Id"] for r in resumenes
            if f["inicio"] - 1 <= _segundos(r["StartTime"]) <= f["fin"]
            and any(m in s.get("Name", "") for s in r.get("ServiceIds", []) for m in SALTOS["agente"])]
    return salida


def _mapa(atributos) -> dict:
    """OTLP JSON keeps attributes as [{key, value: {stringValue|intValue|...}}]; aws/spans as a map. Both read as a map."""
    if isinstance(atributos, dict):
        return atributos
    return {a["key"]: next(iter(a.get("value", {}).values()), None) for a in atributos or []}


def spans_de(documentos: list[dict]) -> tuple[list[dict], list[int]]:
    """ListRetrievedTraces' spans (each a JSON Document) and the bytes of each."""
    return [json.loads(d["Document"]) for d in documentos], [len(d["Document"].encode("utf-8")) for d in documentos]


def _marca(span: dict) -> str:
    return " ".join([str(span.get("name", "")), json.dumps(_mapa((span.get("resource") or {}).get("attributes")))])


def _con_contenido(span: dict, textos_prohibidos: list[str]) -> bool:
    atributos = _mapa(span.get("attributes"))
    if any(k in atributos for k in LLAVES_DE_CONTENIDO):
        return True
    valores = [v for v in atributos.values() if isinstance(v, str)]
    return any(t and t in v for t in textos_prohibidos for v in valores)


def juzgar_traza(spans: list[dict], *, textos_prohibidos: list[str]) -> dict:
    ids = {s.get("spanId") for s in spans}
    padres = [s.get("parentSpanId") or None for s in spans]
    return {
        "spans": len(spans),
        "raices": sum(1 for p in padres if p is None),
        "huerfanos": sum(1 for p in padres if p is not None and p not in ids),
        "saltos": {salto: any(m in _marca(s) for s in spans for m in marcas) for salto, marcas in SALTOS.items()},
        "sin_contenido": not any(_con_contenido(s, textos_prohibidos) for s in spans),
        "inicios_ms": [round((int(s["endTimeUnixNano"]) - int(s["startTimeUnixNano"])) / 1e6, 1) for s in spans
                       if _es_inicio(s) and s.get("startTimeUnixNano") is not None
                       and s.get("endTimeUnixNano") is not None],
    }


def _es_inicio(span: dict) -> bool:
    """A cold start span: Initialization in X-Ray segments, Init/LambdaExecutionEnvironment in OTEL retrievals."""
    nombre = str(span.get("name", "")).lower()
    return nombre in ("init", "initialization") or nombre.startswith("init/")


def redactar_traza(spans: list[dict], cuentas) -> list[dict]:
    """The repository's redaction (accounts, tokens, emails) plus user IDs (UUIDs, Cognito's subjects)."""
    def uuids(v):
        if isinstance(v, dict):
            return {k: uuids(x) for k, x in v.items()}
        if isinstance(v, list):
            return [uuids(x) for x in v]
        return UUID.sub("<id>", v) if isinstance(v, str) else v
    return uuids(redactar(spans, cuentas))


def _lote(xray, ids: list[str], desde: datetime, hasta: datetime, reloj, dormir) -> list[dict]:
    """One StartTraceRetrieval (100 IDs at most), polled until it ends or the wait passes, then every page."""
    token = xray.start_trace_retrieval(TraceIds=ids, StartTime=desde, EndTime=hasta)["RetrievalToken"]
    limite = reloj() + ESPERA_RECUPERACION_S
    r = xray.list_retrieved_traces(RetrievalToken=token, TraceFormat="OTEL")
    while r.get("RetrievalStatus") in ("SCHEDULED", "RUNNING") and reloj() <= limite:
        dormir(SONDEO_S)
        r = xray.list_retrieved_traces(RetrievalToken=token, TraceFormat="OTEL")
    if r.get("RetrievalStatus") != "COMPLETE":
        raise SystemExit(f"trace retrieval ended {r.get('RetrievalStatus')}; run trazas again")
    trazas = list(r.get("Traces", []))
    while r.get("NextToken"):
        r = xray.list_retrieved_traces(RetrievalToken=token, TraceFormat="OTEL", NextToken=r["NextToken"])
        trazas += r.get("Traces", [])
    return trazas


def recuperar(xray, ids: list[str], desde: datetime, hasta: datetime, *, reloj=time.time,
              dormir=time.sleep) -> list[dict]:
    """The traces from aws/spans in OTEL form (StartTraceRetrieval, ListRetrievedTraces): with Transaction Search on,
    BatchGetTraces does not find them (API_BatchGetTraces, read 2026-12-06)."""
    return [t for i in range(0, len(ids), 100) for t in _lote(xray, ids[i:i + 100], desde, hasta, reloj, dormir)]


def _w3c(id_traza: str) -> str:
    """The X-Ray ID 1-<8 hex>-<24 hex> as the 32 hex of W3C, the form OTEL retrievals return."""
    return id_traza.removeprefix("1-").replace("-", "")


def por_id(trazas) -> dict[str, dict]:
    """Retrieved traces keyed by their W3C ID, whichever form they came in."""
    return {_w3c(t["Id"]): t for t in trazas}


def juzgar_preguntas(por_pregunta: dict[str, list[str]], recuperadas: dict[str, dict], *, textos_prohibidos: list[str],
                     cuentas) -> tuple[dict, list[dict] | None]:
    """Each question's traces judged and measured; the proposal's first trace, redacted, is the example. `recuperadas`
    is keyed by W3C ID (por_id)."""
    juicios, ejemplo = {}, None
    for pregunta, trazas in por_pregunta.items():
        juicios[pregunta] = []
        for i in trazas:
            spans, bytes_ = spans_de(recuperadas.get(_w3c(i), {}).get("Spans", []))
            juicios[pregunta].append({"traza": i, **juzgar_traza(spans, textos_prohibidos=textos_prohibidos),
                                      "bytes_por_span": bytes_})
            if pregunta == "propuesta" and ejemplo is None:
                ejemplo = redactar_traza(spans, cuentas)
    return juicios, ejemplo


# ---------------------------------------------------------------- files and Cost Explorer

def _modulo(nombre: str, ruta: Path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


_CAPACIDAD = _modulo("capacidad_vivo_trazas", S20 / "capacidad" / "vivo.py")
_COSTO_SEMANA = _modulo("costo_semana_trazas", S19 / "costos" / "costo_semana.py")   # the shared one-call ledger


def escribir(nombre: str, datos, cuentas=()) -> Path:
    """Activity 6's writer (redacted, sorted JSON) into this activity's folder."""
    return _CAPACIDAD.escribir(nombre, datos, cuentas, carpeta=SALIDA)


def solicitud_ce(dias: tuple[str, str]) -> dict:
    """DAILY UnblendedCost by service and record type: X-Ray, the model and the logs carry no project tag."""
    return {"TimePeriod": {"Start": dias[0], "End": dias[1]}, "Granularity": "DAILY", "Metrics": ["UnblendedCost"],
            "GroupBy": [{"Type": "DIMENSION", "Key": "SERVICE"}, {"Type": "DIMENSION", "Key": "RECORD_TYPE"}]}


def costo(cliente, dias: tuple[str, str], registro: Path = REGISTRO_CE) -> dict:
    """The one GetCostAndUsage call through the shared ledger (recorded before it is made, MAX_LLAMADAS_CE)."""
    registro.parent.mkdir(parents=True, exist_ok=True)
    respuesta = _COSTO_SEMANA.llamada_registrada(cliente, registro, solicitud_ce(dias), MAX_LLAMADAS_CE)
    filas = [{"dia": d["TimePeriod"]["Start"], "servicio": g["Keys"][0], "tipo": g["Keys"][1],
              "usd": float(g["Metrics"]["UnblendedCost"]["Amount"])}
             for d in respuesta["ResultsByTime"] for g in d.get("Groups", [])]
    por_servicio: dict[str, float] = {}
    for f in (f for f in filas if f["tipo"] == "Usage"):
        por_servicio[f["servicio"]] = round(por_servicio.get(f["servicio"], 0.0) + f["usd"], 6)
    return {"periodo": {"inicio": dias[0], "fin_exclusivo": dias[1]}, "filas": filas,
            "uso_usd": round(sum(por_servicio.values()), 6), "por_servicio": por_servicio, "estimacion": ESTIMACION}


def dias_costo(datos: dict, hoy: str) -> tuple[str, str]:
    """From the stack's first UTC day to today, exclusive: refused until the run's last day (fecha_utc) is complete."""
    if hoy <= datos["fecha_utc"]:
        raise SystemExit("costo runs at least a day after the run, so the run's last day is complete")
    return datos["inicio_pila_utc"][:10], hoy


def plan() -> dict:
    limite = K.politica_de_la_tarea({}).tarea
    return {"estimacion": ESTIMACION,
            "topes": {"modelo_usd": TOPE_USD, "modelo_tokens": TOPE_TOKENS, "tope_total_usd": TOPE_TOTAL_USD,
                      "costo_pila_usd_h": COSTO_PILA_USD_H, "desmontaje_s": DESMONTAJE_S, "margen_h": MARGEN_H,
                      "reserva_por_pregunta": {"usd": limite.usd, "tokens": limite.tokens}},
            "fases": [{"fase": "preguntas", "perfil": "manuel-admin", "agente": "TRAZAS_OTLP=on, gateway, KB_ID",
                       "preguntas": ["propuesta (comprador)", *PREGUNTAS_ANALISTA]},
                      {"fase": "trazas", "perfil": "semana19-lectura", "costo": "read-only"},
                      {"fase": "costo", "perfil": "semana19-lectura", "llamadas_maximas": MAX_LLAMADAS_CE}]}


# ---------------------------------------------------------------- live (pragma: no cover)

def _hoy_utc() -> str:  # pragma: no cover
    return datetime.now(timezone.utc).date().isoformat()


def _descartar(carpeta: Path = SALIDA) -> None:  # pragma: no cover
    actual = carpeta / "preguntas.json"
    if actual.exists():
        actual.rename(carpeta / f"preguntas_descartada_{1 + len(list(carpeta.glob('preguntas_descartada_*.json')))}.json")


def _fila(medida: dict, usuario: str) -> dict:  # pragma: no cover
    """What a question leaves in the repository: no answer text, only what the traces need."""
    claves = ("id_tarea", "estado", "motivo", "inicio", "fin", "latencia_s", "run_id", "costo_usd", "tokens_entrada",
              "tokens_salida", "tokens_cache_lectura", "tokens_cache_escritura", "pasos", "herramientas")
    propuso = any(h.get("gen_ai.tool.name") == "proponer_orden_compra" and h.get("lab.tool.status") == "ok"
                  for h in medida.get("spans_herramientas") or [])
    return {**{k: medida.get(k) for k in claves}, "usuario": usuario, "propuso": propuso,
            "herramientas_usadas": sorted({h.get("gen_ai.tool.name") for h in medida.get("spans_herramientas") or []} - {None})}


def correr_preguntas(perfil: str) -> Path:  # pragma: no cover
    import importlib.util
    spec = importlib.util.spec_from_file_location("aprobacion_e2e_trazas", S19 / "eval" / "aprobacion_e2e.py")
    A = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(A)
    from agentes import comparar as C
    aws = A.AwsAprobacion(perfil)
    exigir_agente(aws.lam.get_function_configuration(FunctionName=aws.e.computo["ArnAgente"])["Environment"]["Variables"])
    inicio_pila = inicio_de_la_pila(aws.s.client("cloudformation").describe_stacks()["Stacks"])
    (sku,) = A.elegir_skus(aws.skus_pendientes(), 1)
    lista = preguntas(sku=sku, cedis=aws.un_cedis())
    _descartar()
    previo_usd, previo_tokens = gastado()
    limite, filas = K.politica_de_la_tarea({}).tarea, []
    for p in lista:
        horas = (datetime.now(timezone.utc) - inicio_pila).total_seconds() / 3600
        usd = previo_usd + sum(float(f.get("costo_usd") or 0) for f in filas)
        tokens = previo_tokens + sum(_tokens(f) for f in filas)
        motivo = cabe_otra(horas_pila=horas, gastado_usd=usd, gastado_tokens=tokens, limite=limite)
        if motivo:
            filas.append({"id_tarea": p["tarea"]["id"], "usuario": p["usuario"], "estado": "no_corrida", "motivo": motivo})
            continue
        medida = C.medir_api(p["tarea"], "gateway", token=aws.token(p["usuario"]), http=aws.http,
                             spans_entre=aws.e.spans_entre)
        filas.append(_fila(medida, p["usuario"]))
    textos = [p["tarea"]["tarea"] for p in lista]
    return escribir("preguntas.json", {
        "fecha_utc": _hoy_utc(), "inicio_pila_utc": inicio_pila.isoformat(), "filas": filas,
        "gasto": {"usd": round(sum(float(f.get("costo_usd") or 0) for f in filas), 6),
                  "tokens": sum(_tokens(f) for f in filas)},
        "topes": plan()["topes"], "textos_preguntas": textos}, aws.cuentas())


def correr_trazas(perfil: str) -> Path:  # pragma: no cover
    import boto3
    s = boto3.Session(profile_name=perfil, region_name="us-east-1")
    cuenta = s.client("sts").get_caller_identity()["Account"]
    datos = json.loads((SALIDA / "preguntas.json").read_text(encoding="utf-8"))
    filas = [f for f in datos["filas"] if f.get("inicio") is not None]
    desde = datetime.fromtimestamp(min(f["inicio"] for f in filas) - 60, timezone.utc)
    hasta = datetime.fromtimestamp(max(f["fin"] for f in filas) + 300, timezone.utc)
    xray = s.client("xray")
    resumenes = [t for p in xray.get_paginator("get_trace_summaries").paginate(StartTime=desde, EndTime=hasta)
                 for t in p["TraceSummaries"]]
    por_pregunta = trazas_por_pregunta(filas, resumenes)
    ids = sorted({i for v in por_pregunta.values() for i in v})
    recuperadas = por_id(recuperar(xray, ids, desde, hasta)) if ids else {}
    juicios, ejemplo = juzgar_preguntas(por_pregunta, recuperadas, textos_prohibidos=datos["textos_preguntas"],
                                        cuentas=[cuenta])
    indexado = json.loads(json.dumps(xray.get_indexing_rules().get("IndexingRules", []), default=str))  # ModifiedAt
    if ejemplo is not None:
        escribir("ejemplo_traza.json", ejemplo, [cuenta])
    return escribir("trazas.json", {"fecha_utc": _hoy_utc(), "ventana_utc": [desde.isoformat(), hasta.isoformat()],
                                    "resumenes_en_la_ventana": len(resumenes), "por_pregunta": juicios,
                                    "reglas_de_indexado": indexado}, [cuenta])


def correr_costo(perfil: str) -> Path:  # pragma: no cover
    import boto3
    datos = json.loads((SALIDA / "preguntas.json").read_text(encoding="utf-8"))
    dias = dias_costo(datos, _hoy_utc())
    ce = boto3.Session(profile_name=perfil, region_name="us-east-1").client("ce")
    return escribir("costo.json", costo(ce, dias))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("fase", nargs="?", choices=("preguntas", "trazas", "costo"))
    ap.add_argument("--si", "--yes", action="store_true", help="act (by default it only simulates)")
    a = ap.parse_args(argv)
    if not a.si or a.fase is None:
        print(json.dumps(plan(), ensure_ascii=False, indent=2))
        print("Simulation: no AWS calls were made. Name a phase and add --si (--yes) to act.")
        return 0
    perfil = os.environ.get("S19_PERFIL", "manuel-admin")  # pragma: no cover
    fases = {"preguntas": correr_preguntas, "trazas": correr_trazas, "costo": correr_costo}  # pragma: no cover
    print(fases[a.fase](perfil))  # pragma: no cover
    return 0  # pragma: no cover


if __name__ == "__main__":
    sys.exit(main())
