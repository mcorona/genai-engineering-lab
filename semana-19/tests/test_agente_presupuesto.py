"""Week 19, activity 6: the week 17 budget applied to the agent's calls, offline ($0, no model)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S19))

from agente.presupuesto import Precios, Presupuesto  # noqa: E402
from presupuestos.politica import Limite, Politica  # noqa: E402

PRECIOS = Precios(entrada_1m=1.1, salida_1m=5.5)
# The agent runs Haiku 4.5. Its price is in week 7's table (semana-07/prices.json, key anthropic:<this id>).
MODELO = "claude-haiku-4-5-20251001"


def _pol(usd=1.0, tokens=10_000_000):
    return Politica(tarea=Limite(usd=usd, tokens=tokens))


def _respuesta(tin, tout):
    return {"content": [{"type": "text", "text": "ok"}], "stop_reason": "end_turn",
            "usage": {"input_tokens": tin, "output_tokens": tout}}


def test_llamada_dentro_de_presupuesto_pasa_y_acumula_gasto():
    llamadas = []

    def api(c):
        llamadas.append(c)
        return _respuesta(1000, 500)

    p = Presupuesto(_pol(), MODELO, PRECIOS)
    res = p.envolver(api)({"messages": [], "max_tokens": 900})
    assert res["stop_reason"] == "end_turn" and len(llamadas) == 1
    assert p.gastado.tokens == 1500 and p.motivo is None
    assert p.gastado.usd == pytest.approx(1000 * 1.1 / 1e6 + 500 * 5.5 / 1e6)


def test_salida_larga_se_recorta_y_el_siguiente_paso_no_se_envia():
    """Week 21, activity 7: unlike the input-heavy script, consume the granted output tokens exactly."""
    presupuesto = Presupuesto(_pol(tokens=3000), MODELO, PRECIOS)
    enviados = []

    def modelo(cuerpo):
        enviados.append(cuerpo["max_tokens"])
        return _respuesta(100, cuerpo["max_tokens"])

    llamar = presupuesto.envolver(modelo)
    pedido = {"messages": ["x" * 300], "max_tokens": 4000}
    llamar(pedido)
    assert len(enviados) == 1 and 1300 <= enviados[0] <= 2900
    assert presupuesto.gastado.tokens == 100 + enviados[0] <= 3000
    assert llamar(pedido)["stop_reason"] == "max_tokens"
    assert presupuesto.motivo == "presupuesto_tokens" and len(enviados) == 1


def test_tope_de_tokens_corta_sin_llamar_al_modelo():
    llamadas = []
    p = Presupuesto(_pol(tokens=2000), MODELO, PRECIOS)
    envuelta = p.envolver(lambda c: llamadas.append(c) or _respuesta(1000, 500))
    envuelta({"messages": []})            # fits; uses 1500 of the 2000 tokens
    res = envuelta({"messages": []})      # the next call does not fit
    assert res["content"] == [] and res["stop_reason"] == "max_tokens"
    assert p.motivo == "presupuesto_tokens"
    assert len(llamadas) == 1, "no model call once the budget is out"


def test_tope_de_usd_corta_y_nombra_el_motivo():
    llamadas = []
    p = Presupuesto(_pol(usd=0.0001), MODELO, PRECIOS)
    res = p.envolver(lambda c: llamadas.append(c) or _respuesta(0, 0))({"messages": ["x" * 3000]})
    assert res["stop_reason"] == "max_tokens"
    assert p.motivo == "presupuesto_usd"
    assert llamadas == []


def test_parada_por_presupuesto_no_llama_y_deja_el_motivo_para_la_lambda():
    """The wrapper answers the stop; running the loop itself with it is covered when the agent Lambda is tested."""
    p = Presupuesto(_pol(usd=0.0001), MODELO, PRECIOS)
    envuelta = p.envolver(lambda c: pytest.fail("must not call the model"))
    res = envuelta({"messages": ["x" * 3000]})
    assert res["stop_reason"] == "max_tokens" and res["content"] == []
    assert p.motivo in {"presupuesto_usd", "presupuesto_tokens"}


def test_tokens_de_cache_se_suman_por_tarea_y_faltantes_cuentan_cero():
    respuestas = iter([{"content": [], "stop_reason": "end_turn",
                        "usage": {"input_tokens": 5, "output_tokens": 1, "cache_read_input_tokens": 300,
                                  "cache_creation_input_tokens": 40}},
                       _respuesta(5, 1)])
    p = Presupuesto(_pol(), MODELO, PRECIOS)
    envuelta = p.envolver(lambda c: next(respuestas))
    envuelta({"messages": []})
    envuelta({"messages": []})
    assert (p.cache_lectura, p.cache_escritura) == (300, 40)


def test_cada_llamada_registra_su_duracion_sus_tiempos_y_su_costo_con_cache(monkeypatch):
    """Week 20, activity 7 (ADR 0019): the chat span's start and end come from here; activity 3's `ms` and the cost
    with the cache from the same record."""
    from agente import presupuesto as modulo

    class Reloj:
        monotonic = iter([10.0, 10.2505]).__next__
        time_ns = iter([1_765_000_000_000_000_000, 1_765_000_000_250_500_000]).__next__

    monkeypatch.setattr(modulo, "time", Reloj)

    def api(c):
        r = _respuesta(1000, 500)
        r["usage"].update(cache_read_input_tokens=2000, cache_creation_input_tokens=100)
        return r

    p = Presupuesto(_pol(), MODELO, PRECIOS)
    p.envolver(api)({"messages": [], "max_tokens": 900})
    [x] = p.por_llamada
    assert x["ms"] == 250.5
    assert (x["inicio_ns"], x["fin_ns"]) == (1_765_000_000_000_000_000, 1_765_000_000_250_500_000)
    assert x["usd"] == pytest.approx(1000 * 1.1 / 1e6 + 500 * 5.5 / 1e6 + 2000 * 0.11 / 1e6 + 100 * 1.375 / 1e6)
