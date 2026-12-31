"""Week 22, activity 6: one question, run by the worker with Google Cloud's collaborators (ADR 0024, sections 3 to 5).

The loop, the deterministic layer, the budget and the span shape are week 19's, unchanged (`agente.handler.tratar_pregunta`).
What this module adds around them:

- Model Armor on the question before any model call. A block ends the question as `abstenida` with the input refusal of
  week 17, and the loop never runs.
- Model Armor on the final answer and its results before they are stored. The check runs on the loop's answer before the
  deterministic layer's redaction, so it covers at least what the owner reads.
- The model: the provider's adapter behind `ModeloConPrecio`, which prices each call at its own model. Its calls' windows
  give the chat spans their times, which the routed budget path leaves out.
- The tools: week 19's contract over HTTPS, with a Google-signed ID token for the tools service. Any failure, whatever its
  text, reaches the model as a closed error.
Verdicts are logged by stage and action, never with their text. The tenant claim leaves in the span lines and in the traces
as its pseudonym, as the user already does: no claim is written outside the store.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Callable

from adaptadores import modelo, modelo_gemini, modelo_vertex, precios
from agente import capa_determinista as C
from agente import construccion, handler
from agente.trazado import Trazado
from herramientas import contrato
from instrumentacion import esquema
from servicio import registro

TIMEOUT_HERRAMIENTA_S = 60.0
MODELO_BUCLE = "claude-haiku-4-5-20251001"   # the loop's name for its own cost table; each call is priced at the provider's
ESFUERZO = "low"
SERVICIO = "worker"
MODELOS = {"gemini": modelo_gemini, "vertex": modelo_vertex}
TEXTO_SALIDA_BLOQUEADA = {
    "es": "No puedo dar esta respuesta: no superó la revisión de seguridad de la salida. Reformula la pregunta.",
    "en": "I cannot provide this answer because it failed the output safety check. Please rephrase the question.",
}
# The approval workflow is not ported: the agent never gets the purchase-order proposal (week 19 keeps it for AWS only).
DEFINICIONES = [d for d in C.definiciones_semana19() if d["name"] != "proponer_orden_compra"]
# The week 13 loop, loaded from its file once at import (construccion.cargar_bucle_semana13 isolates its package names).
CLASE_AGENTE, MODULO_BUCLE = construccion.cargar_bucle_semana13()


@dataclass(frozen=True)
class Dependencias:
    guardrail: Any                       # guardrail.ModelArmor: revisar_entrada, revisar_salida
    proveedor_modelo: str                # "gemini" | "vertex"
    cliente_modelo: Any                  # the provider's SDK client, or a double
    politica: Any                        # week 17's Politica for the task
    url_herramientas: str                # the tools service's base URL (https)
    identidad: Callable[[str], str]      # audience -> Google-signed ID token
    post: Callable[..., tuple[int, bytes]]   # https.post's shape
    envio_trazas: Any                    # the trace sender's `enviar(spans, recurso=...)`
    exportar: Callable[[str], None]      # one line per span
    registrar: Callable[[dict], None]    # one JSON line per event


def correr(evento: dict, dep: Dependencias) -> dict:
    """Runs one question. `evento` is what week 19's worker gives: id, claims, pregunta, traza and max_segundos."""
    # One deadline for the loop and the tools, counted from the request: the input check is inside it.
    vence = time.monotonic() + evento["max_segundos"]
    run = handler.run_id_de(evento["id"])
    alcance = handler.alcance_desde_claims(evento["claims"])
    entrada = dep.guardrail.revisar_entrada(evento["pregunta"])     # before any model call
    _registrar(dep, run, "input", entrada)
    api = _api_modelo(dep)
    salidas: list = []
    restante = max(0.0, vence - time.monotonic())      # for the language correction: what the input check left
    res = handler.tratar_pregunta(
        evento["pregunta"], alcance,
        agente_factory=_fabrica(dep, run, entrada, salidas, vence),
        llamar_herramienta=llamador_de_herramientas(dep, vence),
        definiciones=DEFINICIONES, api_modelo=api, politica=dep.politica,
        precios=precios.PRECIOS_POR_MODELO[_modulo(dep).MODELO], exportar=_sin_tenant(dep.exportar), run_id=run,
        precios_por_modelo=precios.PRECIOS_POR_MODELO, envio_trazas=dep.envio_trazas,
        plazo_s=restante, modelo=_modulo(dep).MODELO,
        trazado=_TrazadoConVentanas.desde_evento(evento.get("traza"), ventanas=api.ventanas))
    decisiones = [_decision("input", entrada), *res.decisiones, *(_decision("output", v) for v in salidas)]
    return {"estado": res.estado, "respuesta": res.respuesta, "decisiones": decisiones, "resultados": res.resultados,
            "motivo": res.motivo, "generated_by": getattr(res, "generated_by", None)}


def llamador_de_herramientas(dep: Dependencias, vence: float) -> Callable[[str, dict], dict]:
    """The tools call of contract 3: POST {url}/herramientas with the ID token of the tools service. `vence` is the loop's
    deadline on the monotonic clock. Any failure, whatever its text, is week 13's closed error
    (`herramienta_no_disponible`)."""
    destino = dep.url_herramientas.rstrip("/") + "/herramientas"

    def pedir(nombre: str, args: dict) -> dict | None:
        try:
            cuerpo = json.dumps(contrato.entrada_de_herramienta(nombre, args), ensure_ascii=False).encode("utf-8")
            cabeceras = {"Content-Type": "application/json",
                         "Authorization": "Bearer " + dep.identidad(dep.url_herramientas)}
            estado, datos = dep.post(destino, cuerpo, cabeceras, _plazo(vence))
        except Exception:
            return None      # whatever failed, the model learns only that the tool did not answer
        return registro.objeto_json(datos) if estado == 200 else None

    def llamar(nombre: str, args: dict) -> dict:
        # Past the deadline the loop stops after this step: its tools would only delay the end.
        objeto = pedir(nombre, args) if time.monotonic() < vence else None
        return construccion._al_contrato_semana13(objeto, fallo=objeto is None)

    return llamar


def _plazo(vence: float) -> float:
    """The call's timeout: the tools' 60 s, or what is left of the loop's deadline, never under one second."""
    return max(1.0, min(TIMEOUT_HERRAMIENTA_S, vence - time.monotonic()))


def _modulo(dep: Dependencias):
    return MODELOS[dep.proveedor_modelo]


def _api_modelo(dep: Dependencias) -> precios.ModeloConPrecio:
    """The model as the budget's routed path reads it: one candidate, priced at the provider's model."""
    return precios.ModeloConPrecio(modelo.crear(dep.proveedor_modelo, cliente=dep.cliente_modelo), _modulo(dep).MODELO)


def _fabrica(dep: Dependencias, run: str | None, entrada, salidas: list, vence: float) -> Callable[[Any, Any], Any]:
    def fabricar(api_envuelta, herramientas):
        idioma = herramientas.alcance.idioma
        if not entrada.permite:
            return _Abstencion(C.N.texto_de_rechazo_de_entrada(entrada.motivo, idioma))
        limites = MODULO_BUCLE.Limites(max_segundos=max(0.0, vence - time.monotonic()))
        agente = CLASE_AGENTE(herramientas, modelo=MODELO_BUCLE, esfuerzo=ESFUERZO, api=api_envuelta, limites=limites)
        return _VigilaSalida(agente, dep, run, salidas, idioma)

    return fabricar


class _Abstencion:
    """The input's refusal, as the loop's result: no model call and no tool call, so the question ends `abstenida`."""

    def __init__(self, texto: str):
        self._texto = texto

    def resolver(self, _tarea: dict):
        return MODULO_BUCLE.Resultado(estado="abstenida", final={"estado": "abstenida", "respuesta": self._texto,
                                                                  "resultados": []},
                                      pasos=0, herramientas=0, tokens_in=0, tokens_out=0, costo_usd=0.0,
                                      segundos=0.0, motivo="guardrail_entrada")


class _VigilaSalida:
    """The loop, with Model Armor on its final answer and results: what the owner reads is what is checked."""

    def __init__(self, agente, dep: Dependencias, run: str | None, salidas: list, idioma: str):
        self._agente, self._dep, self._run, self._salidas = agente, dep, run, salidas
        self._refusal = TEXTO_SALIDA_BLOQUEADA[idioma]

    def resolver(self, tarea: dict):
        r = self._agente.resolver(tarea)
        final = r.final or {}
        if not (final.get("respuesta") or final.get("resultados")):
            return r
        texto = final["respuesta"] + "\n" + json.dumps(final.get("resultados") or [], ensure_ascii=False, default=str)
        veredicto = self._dep.guardrail.revisar_salida(texto)
        _registrar(self._dep, self._run, "output", veredicto)
        self._salidas.append(veredicto)
        if not veredicto.permite:
            r.final = {"estado": "abstenida", "respuesta": self._refusal, "resultados": []}
            r.motivo = "guardrail_salida"
        return r


class _TrazadoConVentanas(Trazado):
    """The question's trace with the chat spans' times. The routed budget path leaves the times of a model call out of
    its record; the model adapter keeps one window per call, in order, and a chat span's `lab.step` is its call's
    position."""

    def __init__(self, ctx, *, ventanas: list, **kw):
        super().__init__(ctx, **kw)
        self._ventanas = ventanas

    def spans_otlp(self, spans: list[dict]) -> list[dict]:
        return super().spans_otlp([self._con_tiempos(s) for s in spans])

    def _con_tiempos(self, span: dict) -> dict:
        span = {**span, "attrs": _con_seudonimo(span["attrs"])}
        if span["tipo"] != "chat" or "inicio_ns" in span:
            return span
        inicio, fin = self._ventanas[span["attrs"]["lab.step"] - 1]
        return {**span, "inicio_ns": inicio, "fin_ns": fin}


def _con_seudonimo(atributos: dict) -> dict:
    """The attributes with the tenant claim as its keyed pseudonym, as the user already is (week 17)."""
    if "lab.tenant.id" not in atributos:
        return atributos
    return {**atributos, "lab.tenant.id": esquema.seudonimo(atributos["lab.tenant.id"])}


def _sin_tenant(escribir: Callable[[str], None]) -> Callable[[str], None]:
    """The span lines' writer, without the tenant claim."""
    def escribir_sin_claim(linea: str) -> None:
        datos = json.loads(linea)
        datos["attrs"] = _con_seudonimo(datos["attrs"])
        escribir(json.dumps(datos, ensure_ascii=False, sort_keys=True))

    return escribir_sin_claim


def _registrar(dep: Dependencias, run: str | None, etapa: str, veredicto) -> None:
    """One line per Model Armor verdict: the run, the stage, the action and the motive. Never the text."""
    dep.registrar({"severity": "INFO", "servicio": SERVICIO,
                   "model_armor": {"run": run, "etapa": etapa, "accion": veredicto.accion,
                                   "motivo": veredicto.motivo}})


def _decision(etapa: str, veredicto) -> dict:
    return {"guardrail": "model_armor", "etapa": etapa, "accion": veredicto.accion, "motivo": veredicto.motivo}
