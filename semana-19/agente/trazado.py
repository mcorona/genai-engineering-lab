"""Week 20, activity 7 (ADR 0019): one question's tracing in the agent Lambda.

The question's context comes from the asynchronous event (`traza`, written by `POST /consultas`). A missing or
malformed one starts a new trace: a question is never refused because of its trace. The `invoke_agent` span is the
child of the caller's span; every other span of the question is the child of `invoke_agent`.

- `propagar(cliente)`: every call of that botocore client carries the question's X-Amzn-Trace-Id, with `invoke_agent`
  as its parent. botocore's own handler would copy the Lambda's `_X_AMZN_TRACE_ID` instead; this one wins.
- `cabeceras_http()`: the same context for the gateway's MCP session (X-Amzn-Trace-Id and W3C traceparent).
- `spans_otlp(spans)`: the spans (already past the locked shape) with trace, span and parent ids and their times.
  A span without its own times is left out and counted: a time is never made up.
- `exportador(envio, recurso)`: the `trazar` callable the handler gives to `tratar_pregunta`.
"""
from __future__ import annotations

import time
from collections import Counter
from typing import Callable

from agente import traza as T


class Trazado:
    def __init__(self, ctx: T.ContextoTraza, *, heredada: bool, ahora_ns: Callable[[], int] = time.time_ns,
                 nuevo_id: Callable[[], str] = T.id_span):
        self.ctx, self.heredada = ctx, heredada
        self._ahora, self._nuevo_id = ahora_ns, nuevo_id
        self.id_agente = nuevo_id()
        self.inicio_ns = ahora_ns()
        self.descartes: Counter = Counter()

    @classmethod
    def desde_evento(cls, traza, **kw) -> "Trazado":
        ctx = T.desde_evento(traza)
        return cls(ctx or T.nueva(), heredada=ctx is not None, **kw)

    def cabecera_xray(self) -> str:
        return T.cabecera_xray(self.ctx, self.id_agente)

    def cabeceras_http(self) -> dict[str, str]:
        return {"X-Amzn-Trace-Id": self.cabecera_xray(), "traceparent": T.traceparent(self.ctx, self.id_agente)}

    def _fijar(self, params, **_):
        params["headers"]["X-Amzn-Trace-Id"] = self.cabecera_xray()

    def propagar(self, cliente) -> None:
        cliente.meta.events.register("before-call", self._fijar)

    def spans_otlp(self, spans: list[dict]) -> list[dict]:
        fin = self._ahora()
        salida = []
        for s in spans:
            if s["tipo"] == "invoke_agent":
                salida.append({**s, "trace": self.ctx.root, "span": self.id_agente, "padre": self.ctx.padre,
                               "inicio_ns": self.inicio_ns, "fin_ns": fin})
            elif "inicio_ns" in s and "fin_ns" in s:
                salida.append({**s, "trace": self.ctx.root, "span": self._nuevo_id(), "padre": self.id_agente})
            else:
                self.descartes["sin_tiempo"] += 1
        return salida

    def exportador(self, envio, recurso: dict[str, str]) -> Callable[[list[dict]], None]:
        def trazar(spans: list[dict]) -> None:
            envio.enviar(self.spans_otlp(spans), recurso=recurso)
        return trazar
