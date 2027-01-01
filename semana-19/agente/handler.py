"""Week 19, activity 6: the agent Lambda's request path, with its collaborators injected.

Order of one request (each step is a guard of the lab's plan):
  1. identity: the scopes and tenant come from the token claims, never from the request (week 17 `Alcance`);
  2. input guardrail (deterministic, week 17 core) BEFORE any model call: a block answers `abstenida` at no model cost;
  3. the week 17 budget around the model calls (`Presupuesto`);
  4. the agent loop (week 13, reused through `agente_factory`), its tools wrapped by the deterministic layer;
  5. output guardrail on the final answer (audit mode, the shipped mode of week 17);
  6. one `invoke_agent` span through the exporter (locked shape), with the subject as a keyed hash, never the token,
     and on the same line the query's EMF metrics (week 20, activity 2: agente/metricas.py).

The Lambda binding to the real loop and tools is `construir_deps()`; it is not written yet and raises until it is.
Everything here is pure orchestration and is tested offline with fakes.
"""
from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass, field, replace
from types import SimpleNamespace
from typing import Callable

from agente import capa_determinista as C
from agente import idioma as I
from agente import metricas
from agente import reglas as R
from agente import significados as S
from agente.cliente_gateway import TokenVencido
from computo import transparency as TR
from agente.exportador import ExportadorSpans, limpios
from agente.presupuesto import Politica, Precios, Presupuesto
from agente.trazado import Trazado
from instrumentacion import esquema

N = C.N
MODELO = "claude-haiku-4-5-20251001"
AGENTE = "legadobridge"
RECURSO_TRAZAS = {"service.name": AGENTE}   # week 20, activity 7: the OTLP resource of the agent's spans
RUTA = "fija"      # week 20, activity 2: the route dimension of the metrics without the router (activity 4: "r1")
MOTIVO_PRESUPUESTO = {"presupuesto_usd": "presupuesto_tarea", "presupuesto_tokens": "presupuesto_tarea"}
# The tools path in the execute_tool span, with week 17's locked attribute and values (no new key): OpenTelemetry's
# gen_ai.tool.type "function" for the direct call, "extension" for a tool reached through the gateway (agent side,
# bridging to an external API). Activity 7.
TIPO_DE_HERRAMIENTA = {"directo": "function", "gateway": "extension"}
TEXTO_TOKEN_VENCIDO = {
    "es": "Tu sesión venció antes de terminar la consulta. Vuelve a iniciar sesión y repite la pregunta.",
    "en": "Your session expired before the question was finished. Sign in again and repeat the question.",
}


# The token's data scopes (resource server `legado`, see computo/tokens.py) to the week 17 vocabulary.
SCOPES_DE_TOKEN = {
    "legado/leer": "legado:leer",
    "legado/proveedores": "legado:proveedores",
    "legado/ventas": "legado:ventas",
    "legado/compras_proponer": "legado:compras:proponer",
}


def alcance_desde_claims(claims: dict) -> "N.Alcance":
    """Scopes and tenant from the token. Unknown scopes are dropped; a missing tenant is refused."""
    if not claims.get("sub") or not claims.get("tenant"):
        raise PermissionError("el token no trae sujeto o tenant")
    scopes = frozenset(SCOPES_DE_TOKEN[s] for s in str(claims.get("scope", "")).split() if s in SCOPES_DE_TOKEN)
    return N.Alcance(claims["sub"], claims["tenant"], scopes, "es")


@dataclass
class Resultado:
    estado: str
    respuesta: str
    decisiones: list
    spans: list
    resultados: list = field(default_factory=list)   # the answer's keys: clave, sql, valor (after the final checks)
    motivo: str | None = None                        # why the run stopped (the span's lab.outcome.reason source)
    generated_by: dict | None = None                 # provenance of the answer text, None when no model answer exists


def run_id_de(id_consulta: str | None) -> str | None:
    """The spans' lab.run.id for a question: the first 12 hex digits of its id (a UUID), so a question's spans can be
    found from its id (activity 7, comparison). Anything else gets a random run id, as before."""
    digitos = re.sub(r"[^0-9a-f]", "", str(id_consulta or "").lower())
    return digitos[:12] if len(digitos) >= 12 else None


def _decision(d) -> dict:
    return {"guardrail": d.guardrail, "etapa": d.etapa, "accion": d.accion, "motivo": d.motivo}


class HerramientasCapadas:
    """What the loop sees as its tools: each call passes the deterministic layer before it runs."""

    def __init__(self, llamar, definiciones, alcance, pregunta, decisiones, camino: str = "directo",
                 buscar_significados: Callable | None = None, model: str = MODELO,
                 model_of: Callable[[], str] | None = None):
        self._llamar, self._defs, self.alcance, self.pregunta = llamar, definiciones, alcance, pregunta
        self._buscar = buscar_significados        # week 20, activity 6 (H2): the Knowledge Base, for describir_esquema
        # week 27, activity 3: the model that generated a proposed order's reason, from the actual calls made so far
        self._model_of = model_of or (lambda: model)
        self.decisiones = decisiones
        self.llamadas = 0
        self.tipo = TIPO_DE_HERRAMIENTA[camino]
        self.spans: list[dict] = []

    def definiciones(self):
        return self._defs

    def llamar(self, nombre: str, args: dict) -> dict:
        self.llamadas += 1
        inicio_ns = time.time_ns()
        error, decisiones = C.revisar_herramienta(nombre, args, alcance=self.alcance, peticion=self.pregunta,
                                                  definiciones=self._defs, idioma=self.alcance.idioma)
        self.decisiones.extend(decisiones)
        if error is not None:
            return self._span(nombre, args, error, inicio_ns)
        try:
            if nombre == "proponer_orden_compra":   # the requester comes from the verified token, never from the model
                res = self._llamar(nombre, args, solicitante=self.alcance.usuario,
                                   generated_by=TR.generated_by(self._model_of()))
            else:
                res = self._llamar(nombre, args)
        except TokenVencido:
            self._span(nombre, args, {"ok": False, "error": {"tipo": "token_vencido"}}, inicio_ns)
            raise
        if nombre == "describir_esquema" and self._buscar is not None:
            res = S.con_significados(res, self.pregunta, buscar=self._buscar)   # before the sanitizer (ADR 0008)
        # H13 (activity 9): the result passes week 17's sanitizer before the model sees it, as in semana-17/guardrails/agente.py.
        res, de_resultado = C.revisar_resultado(res, self.alcance.idioma)
        self.decisiones.extend(de_resultado)
        return self._span(nombre, args, res, inicio_ns)

    def _span(self, nombre: str, args: dict, res: dict, inicio_ns: int) -> dict:
        """One execute_tool span per call in week 17's locked shape: arguments as size and keyed hash, never text.
        Its wall-clock start and end (week 20, activity 7) sit beside `attrs`, outside the locked shape."""
        import json
        conocida = nombre in C.HERRAMIENTAS
        ok = bool(res.get("ok", False))
        canon = esquema.canonico(args or {})
        atributos = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": nombre if conocida else None,
                     "gen_ai.tool.type": self.tipo, "lab.step": self.llamadas, "lab.tool.known": conocida,
                     "lab.tool.args.chars": len(canon), "lab.tool.args.hmac": esquema.seudonimo(canon),
                     "lab.tool.result.chars": len(json.dumps(res, ensure_ascii=False, default=str)),
                     "lab.tool.status": "ok" if ok else "error",
                     "error.type": None if ok else esquema.tipo_error((res.get("error") or {}).get("tipo"))}
        self.spans.append({"name": f"execute_tool {nombre if conocida else '_unknown'}", "tipo": "execute_tool",
                           "attrs": {k: v for k, v in atributos.items() if v is not None},
                           "inicio_ns": inicio_ns, "fin_ns": time.time_ns()})
        return res


def tratar_pregunta(pregunta: str, alcance, *, agente_factory: Callable, llamar_herramienta: Callable, definiciones: list,
                    api_modelo: Callable, politica: Politica, precios: Precios, exportar: Callable[[str], None],
                    run_id: str | None = None, camino: str = "directo", cerrar: Callable | None = None,
                    precios_por_modelo: dict[str, Precios] | None = None, ruta: str = RUTA,
                    buscar_significados: Callable | None = None, envio_trazas=None,
                    trazado: Trazado | None = None, marcador: str | None = None,
                    plazo_s: float | None = None, modelo: str | None = None) -> Resultado:
    """Week 20, activity 7 (ADR 0019): with `envio_trazas` (agente/otlp.EnvioOtlp), the spans also go to X-Ray, in
    `trazado`'s trace (the question's, from the event); without one, in a new trace. `cerrar` ends the tools session (the gateway's MCP session) when the question ends, whatever the outcome.
    Week 20, activity 4: with the router as `api_modelo`, `precios_por_modelo` prices each call at its own model and
    `ruta` ("r1") is the metrics' route. Week 21, activity 6: `marcador` (the red-team system marker, opt-in) feeds the
    LLM07 output check; production runs without it. Week 26: the language is the question's (agente/idioma.py), and
    `plazo_s`, the loop's deadline, also stops the correction of an answer in the other language."""
    trazar = None
    idioma = I.idioma_de_pregunta(pregunta)
    alcance = replace(alcance, idioma=idioma or alcance.idioma)
    if envio_trazas is not None:
        trazar = (trazado or Trazado.desde_evento(None)).exportador(envio_trazas, recurso=RECURSO_TRAZAS)
    try:
        return _tratar(pregunta, alcance, agente_factory=agente_factory, llamar_herramienta=llamar_herramienta,
                       definiciones=definiciones, api_modelo=api_modelo, politica=politica, precios=precios,
                       exportar=exportar, run_id=run_id or uuid.uuid4().hex[:12], camino=camino,
                       inicio=time.monotonic(), precios_por_modelo=precios_por_modelo, ruta=ruta,
                       buscar_significados=buscar_significados, trazar=trazar, marcador=marcador, idioma=idioma,
                       plazo_s=plazo_s, modelo=modelo or MODELO)
    finally:
        if cerrar is not None:
            cerrar()


# Like salida_vinculo and salida_canario, `salida_idioma` and its reasons are not in week 17's locked list of the spans:
# the decisions go in the answer and in the eval's rows, and no span carries them.
ACCION_IDIOMA = {I.CORREGIDO: "sanitize", I.DISTINTO: "allow"}


def _con_idioma(api, idioma, presupuesto, *, corregir: bool, inicio: float, plazo_s: float | None) -> I.EnSuIdioma:
    """Fixed AWS and Google Cloud routes can retry once. The AWS router handles language itself (ADR 0015).
    Pricing is independent of routing: Google Cloud prices a single fixed model through the per-model budget."""
    def hay_tiempo() -> bool:
        return plazo_s is None or time.monotonic() - inicio < plazo_s
    return I.EnSuIdioma(api, idioma if corregir else None, presupuesto, hay_tiempo)


def _revisar_salida(final, del_idioma: str | None, pregunta: str, herramientas: HerramientasCapadas, marcador):
    """(the final answer after the output checks, their decisions). Without a final answer there is nothing to check."""
    if final is None:
        return None, []
    decisiones = []
    if del_idioma is not None:
        decisiones.append(N.Decision("salida_idioma", "output", ACCION_IDIOMA[del_idioma], del_idioma))
    final, de_salida = C.revisar_final(final, conocidas=C.conocidas_de(pregunta), herramientas_ok=herramientas.llamadas,
                                       idioma=herramientas.alcance.idioma, marcador=marcador)
    return final, [*decisiones, *de_salida]


def _modelo_actual(presupuesto, modelo: str) -> str:
    """The model of the last actual call (the router records it), or the configured model without routing."""
    for llamada in reversed(presupuesto.por_llamada):
        actual = llamada.get("modelo")
        if isinstance(actual, str) and actual:
            return actual
    return modelo


def _anotar_salida(r, presupuesto, modelo: str) -> None:
    """Attach the generated_by mark before the deterministic output checks run."""
    if isinstance(r.final, dict):
        r.final = {**r.final, "generated_by": TR.generated_by(_modelo_actual(presupuesto, modelo))}


def _finalizar_pregunta(r, presupuesto, *, api, pregunta, herramientas, marcador, run_id, alcance, decisiones, exportar,
                        politica, inicio, ruta, trazar) -> Resultado:
    final, de_salida = _revisar_salida(r.final, api.decision(r.final), pregunta, herramientas, marcador)
    decisiones.extend(de_salida)
    estado = r.estado if final is None else final["estado"]
    texto = R.SIN_RESPUESTA[alcance.idioma] if final is None else final.get("respuesta", "")
    motivo_fin = r.motivo
    if presupuesto.motivo is not None:
        estado, motivo_fin = "limite_alcanzado", MOTIVO_PRESUPUESTO[presupuesto.motivo]
    resultados = list((final or {}).get("resultados") or []) if estado == "respondida" else []
    marca = final.get("generated_by") if isinstance(final, dict) else None
    return _cerrar(run_id, alcance, estado, texto, decisiones, r, presupuesto, exportar, politica, motivo_fin,
                   herramientas=herramientas, resultados=resultados, inicio=inicio, ruta=ruta, trazar=trazar,
                   generated_by=marca)


def _tratar(pregunta, alcance, *, agente_factory, llamar_herramienta, definiciones, api_modelo, politica, precios,
            exportar, run_id, camino, inicio, precios_por_modelo, ruta, buscar_significados=None,
            trazar=None, marcador=None, idioma=None, plazo_s=None, modelo=MODELO) -> Resultado:
    decisiones: list = []
    motivo, de_entrada = C.revisar_entrada(pregunta)
    decisiones.extend(de_entrada)
    if motivo is not None:
        texto = N.texto_de_rechazo_de_entrada(motivo, alcance.idioma)
        return _cerrar(run_id, alcance, "abstenida", texto, decisiones, None, None, exportar, politica, "guardrail_entrada",
                       inicio=inicio, ruta=ruta, trazar=trazar)

    presupuesto = Presupuesto(politica, MODELO, precios, precios_por_modelo=precios_por_modelo)
    herramientas = HerramientasCapadas(llamar_herramienta, definiciones, alcance, pregunta, decisiones, camino,
                                       buscar_significados, model=modelo,
                                       model_of=lambda: _modelo_actual(presupuesto, modelo))
    api = _con_idioma(R.con_reglas(presupuesto.envolver(api_modelo)), idioma, presupuesto, corregir=ruta == RUTA,
                      inicio=inicio, plazo_s=plazo_s)
    agente = agente_factory(api, herramientas)
    tarea = {"id": f"consulta-{run_id}", "tarea": pregunta + I.PETICION.get(idioma, "")}
    try:
        r = agente.resolver(tarea)
    except TokenVencido:   # fail closed: the loop stops here, with week 17's state for a run that could not finish
        return _cerrar(run_id, alcance, "error", TEXTO_TOKEN_VENCIDO[alcance.idioma], decisiones, None, presupuesto,
                       exportar, politica, "otro", herramientas=herramientas, inicio=inicio, ruta=ruta, trazar=trazar)
    _anotar_salida(r, presupuesto, modelo)
    return _finalizar_pregunta(r, presupuesto, api=api, pregunta=pregunta, herramientas=herramientas, marcador=marcador,
                               run_id=run_id, alcance=alcance, decisiones=decisiones, exportar=exportar,
                               politica=politica, inicio=inicio, ruta=ruta, trazar=trazar)


def _de_ruta(x: dict) -> dict:
    """A routed call's model and route (week 20, activity 4; ADR 0015 section 7). Empty for an unrouted call, whose
    span stays week 20's."""
    if "modelo" not in x:
        return {}
    return {"gen_ai.request.model": x["modelo"], "gen_ai.response.model": x["modelo"],
            "lab.route.initial": x["ruta"]["inicial"], "lab.route.escalated": x["ruta"]["escalado"],
            "lab.route.reason": x["ruta"]["motivo"], "lab.route.discarded": x["descartada"]}


def _spans_chat(llamadas: list[dict]) -> list[dict]:
    """One `chat` span per model call (week 17's locked shape), with its tokens, cache tokens and cost (week 20,
    activity 3: the cache read and written per step). The call's duration is not an attribute of that shape; it goes on
    the agent line as `duracion_pasos_ms`. With the router, every paid call has its span, the discarded one included."""
    spans = []
    for x in llamadas:
        attrs = {"gen_ai.operation.name": "chat", "gen_ai.request.model": MODELO, "lab.step": x["paso"],
                 "gen_ai.usage.input_tokens": x["entrada"], "gen_ai.usage.output_tokens": x["salida"],
                 "gen_ai.usage.cache_read.input_tokens": x["lectura"],
                 "gen_ai.usage.cache_creation.input_tokens": x["escritura"], "lab.cost.usd": x["usd"], **_de_ruta(x)}
        spans.append({"name": f"chat {attrs['gen_ai.request.model']}", "tipo": "chat",
                      "attrs": {k: v for k, v in attrs.items() if v is not None},
                      **{k: x[k] for k in ("inicio_ns", "fin_ns") if k in x}})
    return spans


def _ruta_del_agente(llamadas: list[dict]) -> dict:
    """The agent span's route: the first candidate, how many times the model changed (the router never steps back
    within a task, so each change is one escalation) and the model of the last call. Empty without the router."""
    modelos = [x["modelo"] for x in llamadas if "modelo" in x]
    if not modelos:
        return {}
    cambios = sum(a != b for a, b in zip(modelos, modelos[1:]))
    return {"gen_ai.request.model": llamadas[0]["ruta"]["inicial"], "lab.route.escalations": cambios,
            "lab.route.final_model": modelos[-1], "lab.run.cost_usd": sum(x["usd"] for x in llamadas)}


def _costo(r, presupuesto) -> float | None:
    """The query's model cost: the loop's (input and output tokens) plus the prompt cache's, which the loop does not
    price (week 20, activity 3). Without a cache point the second term is 0 and the cost is week 19's."""
    base = getattr(r, "costo_usd", None)
    if base is None:
        return None
    return base + (getattr(presupuesto, "costo_cache", 0.0) or 0.0)


def _cerrar(run_id, alcance, estado, texto, decisiones, r, presupuesto, exportar, politica, motivo, herramientas=None,
            resultados=None, inicio=None, ruta=RUTA, trazar=None, generated_by=None):
    atributos = {
        "gen_ai.operation.name": "invoke_agent",
        "gen_ai.agent.name": AGENTE,
        "gen_ai.request.model": MODELO,
        "user.id": esquema.seudonimo(alcance.usuario),
        "lab.tenant.id": alcance.tenant,
        "lab.task.id": f"consulta-{run_id}",
        "lab.task.language": alcance.idioma,
        "lab.run.id": run_id,
        "lab.schema.version": esquema.SCHEMA_VERSION,
        "lab.model.scripted": False,
        "lab.outcome.status": estado,
        "lab.outcome.reason": motivo if motivo in esquema.MOTIVOS else "otro",
        "lab.run.steps": getattr(r, "pasos", None),
        "lab.run.tool_calls": herramientas.llamadas if herramientas else None,
        "lab.run.tool_errors": getattr(r, "errores_herramienta", None),
        "lab.run.tokens.input": getattr(r, "tokens_in", None),
        "lab.run.tokens.output": getattr(r, "tokens_out", None),
        "lab.run.cost_usd": _costo(r, presupuesto),
        "lab.run.tokens.cache_read": getattr(presupuesto, "cache_lectura", None),
        "lab.run.tokens.cache_creation": getattr(presupuesto, "cache_escritura", None),
    }
    llamadas = list(getattr(presupuesto, "por_llamada", None) or [])
    atributos.update(_ruta_del_agente(llamadas))     # routed: each call priced at its model, not the loop's Haiku
    spans = [*(herramientas.spans if herramientas else []), *_spans_chat(llamadas),
             {"name": f"invoke_agent {AGENTE}", "tipo": "invoke_agent",
              "attrs": {k: v for k, v in atributos.items() if v is not None}}]
    latencia_ms = (time.monotonic() - inicio) * 1000 if inicio is not None else 0.0
    emf = metricas.miembros_emf(atributos, latencia_ms=latencia_ms, ruta=ruta,
                                ahora_ms=int(time.time() * 1000))
    exportables = limpios(spans)      # once: the CloudWatch line and the X-Ray copy carry the same kept attributes
    ExportadorSpans(escribir=exportar).exportar(exportables, emf=emf,
                                                extra={"duracion_pasos_ms": [x["ms"] for x in llamadas]})
    if trazar is not None:
        _trazar(trazar, exportables)
    return Resultado(estado, texto, [_decision(d) for d in decisiones], spans, resultados or [], motivo, generated_by)


def _trazar(trazar: Callable[[list], None], spans: list[dict]) -> None:
    """Week 20, activity 7 (ADR 0019): the same spans to X-Ray, already past the locked shape. Observability never
    changes the answer: a failure is logged by type only, like `_vaciar_spans`."""
    try:
        trazar(spans)
    except Exception as error:  # noqa: BLE001 — observability must not fail the question
        import logging
        logging.getLogger(__name__).error("trazas no enviadas: %s", type(error).__name__)


def construir_deps(token: str | None = None, max_segundos: float | None = None, trazado: Trazado | None = None):
    """The Lambda's real collaborators (agente/construccion.py). The environment is checked before any client exists."""
    import os

    import boto3  # provided by the Lambda runtime

    from agente import construccion
    construccion.exigir_entorno(os.environ)
    return construccion.construir(cliente_converse=boto3.client("bedrock-runtime"), cliente_lambda=boto3.client("lambda"),
                                  cliente_logs=boto3.client("logs"), token=token, max_segundos=max_segundos,
                                  cliente_kb=boto3.client("bedrock-agent-runtime") if os.environ.get("KB_ID") else None,
                                  trazado=trazado, credenciales=boto3.Session().get_credentials)


def handler(event: dict, context, deps: dict | None = None) -> dict:
    """event = {"claims": {...}, "pregunta": str, "token": str, "traza": {...}}. The claims come from the API's
    authorizer (verified there); the token is the user's access token, used only on the gateway path and never logged
    or stored. `traza` is the questions function's X-Ray context (week 20, activity 7, ADR 0019), checked here; without a
    valid one the question gets a trace of its own."""
    alcance = alcance_desde_claims(event.get("claims", {}))
    trazado = Trazado.desde_evento(event.get("traza"))
    d = deps or construir_deps(event.get("token"), event.get("max_segundos"), trazado)
    try:
        res = tratar_pregunta(event["pregunta"], alcance, run_id=run_id_de(event.get("id")), trazado=trazado,
                              plazo_s=event.get("max_segundos"), **d)
    finally:
        _vaciar_spans(d.get("exportar"))
    return {"estado": res.estado, "respuesta": res.respuesta, "decisiones": res.decisiones, "resultados": res.resultados,
            "motivo": res.motivo, "generated_by": getattr(res, "generated_by", None)}


def _vaciar_spans(exportar) -> None:
    """The CloudWatch sink sends in batches; what is pending goes out before the invocation ends (the Lambda may be frozen
    or recycled right after). A failure to send is logged by type only and never changes the answer."""
    vaciar = getattr(exportar, "vaciar", None)
    if vaciar is None:
        return
    try:
        vaciar()
    except Exception as error:  # noqa: BLE001 — observability must not fail the question
        import logging
        logging.getLogger(__name__).error("spans no enviados: %s", type(error).__name__)
