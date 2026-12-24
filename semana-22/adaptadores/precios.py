"""Week 22, activity 6: each Google Cloud model at its own price, inside week 19's unchanged budget (ADR 0024 §5).

Without a router, `Presupuesto` asks week 17's policy with week 7's table, which has no Google Cloud price: the per-task cap
would be computed at Claude's. Its routed path (week 20) prices every call at the model that served it and puts that model on
the call's span, so a provider with one model enters there as a router with one candidate, which never resends.
"""
from __future__ import annotations

import time
from typing import Any, Callable

from agente.presupuesto import Precios

from . import modelo_gemini, modelo_vertex

# USD per million tokens: Gemini on the `us` multi-region (non-global) endpoint, Claude in `us-east5`. Output includes the
# thinking tokens. semana-22/resultados/precios.json has the source of each; the test compares them.
PRECIOS_POR_MODELO = {
    modelo_gemini.MODELO: Precios(entrada_1m=1.65, salida_1m=9.90, cache_lectura_1m=0.165, cache_escritura_1m=0.0),
    modelo_vertex.MODELO: Precios(entrada_1m=1.1, salida_1m=5.5, cache_lectura_1m=0.11, cache_escritura_1m=1.375),
}


class ModeloConPrecio:
    """The loop's `api` as the budget's routed path reads it: `siguiente` names the model of the next call, and the answer
    lists the calls it took. `ventanas` keeps the start and end of each one, which that path leaves out of its record."""

    permitir: Any = None         # the budget sets it, for a router's resend: there is none here

    def __init__(self, api: Callable[[dict], dict], modelo: str, *, ahora_ns: Callable[[], int] = time.time_ns):
        if modelo not in PRECIOS_POR_MODELO:
            raise ValueError(f"no verified price for {modelo}: the budget cannot be enforced without one")
        self._api, self._modelo, self._ahora = api, modelo, ahora_ns
        self.ventanas: list[tuple[int, int]] = []

    def siguiente(self, _cuerpo: dict) -> str:
        return self._modelo

    def __call__(self, cuerpo: dict) -> dict:
        inicio = self._ahora()
        respuesta = self._api(cuerpo)
        self.ventanas.append((inicio, self._ahora()))
        ruta = {"inicial": self._modelo, "escalado": False, "motivo": None}
        return {**respuesta, "_llamadas": [{"modelo": self._modelo, "usage": respuesta["usage"], "ruta": ruta,
                                            "descartada": False}]}
