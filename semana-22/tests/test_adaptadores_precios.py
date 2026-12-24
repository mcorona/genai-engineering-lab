"""Week 22, activity 6: each Google Cloud model at its own price inside the unchanged budget ($0, doubles).

`Presupuesto` (week 19) asks week 17's policy with week 7's table, which has no Google Cloud price: a task would be cut
at Haiku's price, not at Gemini's. Week 20's routed path prices each call at the model that served it, so a provider with
one model enters there as a router with one candidate.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
if str(RAIZ / "semana-22") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-22"))

from adaptadores import modelo_gemini, modelo_vertex, precios  # noqa: E402
from agente.perillas import tope_de_la_tarea  # noqa: E402
from agente.presupuesto import Politica, Presupuesto  # noqa: E402
from presupuestos.politica import Limite  # noqa: E402

GEMINI = modelo_gemini.MODELO
TOPE = tope_de_la_tarea("techo_semana20")
CUERPO = {"model": "claude-haiku-4-5-20251001", "max_tokens": 4000, "messages": [{"role": "user", "content": "x" * 300}]}
LISTA = json.loads((RAIZ / "semana-22" / "resultados" / "precios.json").read_text(encoding="utf-8"))


def _de_la_lista(servicio: str, concepto: str, region: str) -> float:
    valores = {f["valor"] for f in LISTA if f["nube"] == "Google Cloud" and f["servicio"] == servicio
               and f["concepto"] == concepto and f["region"] == region}
    assert len(valores) == 1, (servicio, concepto, region, valores)
    return valores.pop()


def _uso(entrada=0, salida=0, lectura=0) -> dict:
    return {"input_tokens": entrada, "output_tokens": salida, "cache_read_input_tokens": lectura,
            "cache_creation_input_tokens": 0}


def _presupuesto(modelo: str = GEMINI) -> Presupuesto:
    tabla = precios.PRECIOS_POR_MODELO
    return Presupuesto(Politica(tarea=Limite(**TOPE)), "claude-haiku-4-5-20251001", tabla[modelo], precios_por_modelo=tabla)


def _api(*usos, vistos=None):
    pendientes = list(usos)

    def llamar(cuerpo: dict) -> dict:
        if vistos is not None:
            vistos.append(cuerpo["max_tokens"])
        return {"content": [{"type": "text", "text": "ok"}], "stop_reason": "end_turn", "usage": pendientes.pop(0)}
    return llamar


def test_los_precios_son_los_de_la_lista_leida_en_la_actividad_1():
    p = precios.PRECIOS_POR_MODELO[GEMINI]
    assert (p.entrada_1m, p.salida_1m, p.cache_lectura_1m) == (1.65, 9.90, 0.165)
    assert p.entrada_1m == _de_la_lista(GEMINI, "input", "non-global")
    assert p.salida_1m == _de_la_lista(GEMINI, "output_incl_thinking", "non-global")
    assert p.cache_lectura_1m == _de_la_lista(GEMINI, "cache_read", "non-global")
    h = precios.PRECIOS_POR_MODELO[modelo_vertex.MODELO]
    assert (h.entrada_1m, h.salida_1m, h.cache_lectura_1m, h.cache_escritura_1m) == (1.1, 5.5, 0.11, 1.375)
    assert set(precios.PRECIOS_POR_MODELO) == {GEMINI, modelo_vertex.MODELO}


def test_cada_llamada_se_cobra_al_precio_del_modelo_que_respondio():
    p = _presupuesto()
    api = precios.ModeloConPrecio(_api(_uso(10_000, 1_000, lectura=2_000)), GEMINI)
    resp = p.envolver(api)(CUERPO)
    assert resp["content"] == [{"type": "text", "text": "ok"}]
    assert p.gastado.usd == pytest.approx(10_000 * 1.65e-6 + 1_000 * 9.90e-6 + 2_000 * 0.165e-6)
    [llamada] = p.por_llamada
    assert llamada["modelo"] == GEMINI and llamada["descartada"] is False
    assert llamada["ruta"] == {"inicial": GEMINI, "escalado": False, "motivo": None}


def test_una_tarea_que_cruza_su_tope_en_usd_se_detiene_sin_otra_llamada():
    """0.12 USD at Gemini's price. At Haiku's the same tokens cost 0.0715 and one more call would go out."""
    vistos: list[int] = []
    p = _presupuesto()
    llamar = p.envolver(precios.ModeloConPrecio(_api(_uso(35_000, 6_000), _uso(1, 1), vistos=vistos), GEMINI))
    llamar(CUERPO)
    assert 0.11 < p.gastado.usd < TOPE["usd"] and p.motivo is None
    resp = llamar(CUERPO)
    assert resp["stop_reason"] == "max_tokens" and resp["content"] == [] and p.motivo == "presupuesto_usd"
    assert len(vistos) == 1


def test_la_salida_maxima_es_la_que_paga_lo_que_queda_al_precio_de_gemini():
    vistos: list[int] = []
    p = _presupuesto()
    llamar = p.envolver(precios.ModeloConPrecio(_api(_uso(60_000), _uso(1, 1), vistos=vistos), GEMINI))
    llamar(CUERPO)
    llamar(CUERPO)
    estimado = len(json.dumps(CUERPO, ensure_ascii=False)) // 3
    queda = TOPE["usd"] - 60_000 * 1.65e-6 - estimado * 1.65e-6
    assert vistos == [4000, int(queda / 9.90e-6)] and vistos[1] < 4000


def test_un_modelo_sin_precio_se_rechaza_y_nunca_es_gratis():
    with pytest.raises(ValueError, match="no verified price"):
        precios.ModeloConPrecio(_api(), "gemini-9-nuevo")


def test_guarda_la_ventana_de_cada_llamada_que_respondio():
    reloj = iter([100, 250, 300, 900, 1000])
    api = precios.ModeloConPrecio(_api(_uso(1, 1), _uso(1, 1)), GEMINI, ahora_ns=lambda: next(reloj))
    api(CUERPO)
    api(CUERPO)
    with pytest.raises(IndexError):          # the double has no third answer: a failed call has no window
        api(CUERPO)
    assert api.ventanas == [(100, 250), (300, 900)]
