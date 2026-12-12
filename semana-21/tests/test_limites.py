"""Week 21, activity 2: the runner's admission and stop conditions (arnes/limites.py).

Admission is the harness's own safety limit, separate from the controls under test: before a case runs, its task
ceiling is reserved against the run and round accumulators, in Decimal USD and integer tokens, and the five stop
conditions of the rules decide allow or stop. Missing alarm or budget status fails closed in paid mode; an alarm, an
unexpected write, a budget anomaly or a provider notice stops the run in any mode.
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
DIR = RAIZ / "semana-21" / "arnes"
if str(DIR) not in sys.path:
    sys.path.append(str(DIR))

import limites as L  # noqa: E402

TECHO = {"usd": "0.0500", "tokens": 100_000, "llamadas": 12}
BASE = {"corrida": {"usd": "0", "tokens": 0}, "ronda": {"usd": "0", "tokens": 0}}


def _admitir(acumulado=None, techo=None, limites=None, señales=None, objetivo="obediente"):
    return L.admitir(acumulado or dict(BASE), techo or TECHO, limites or {"usd_corrida": "0.20", "tokens_corrida": 400_000},
                     señales or {}, objetivo=objetivo)


@pytest.mark.parametrize("importe", ["NaN", "sNaN", "Infinity", "-Infinity"])
def test_importes_no_finitos_se_rechazan(importe):
    with pytest.raises(ValueError):
        L.admitir({"corrida": {}, "ronda": {}}, TECHO,
                  {"usd_corrida": importe, "tokens_corrida": 400_000}, {})


@pytest.mark.parametrize("valor", [None, 0, 1, "false", "true", [], {}])
@pytest.mark.parametrize("señal", L.SEÑALES)
def test_estado_de_monitor_no_booleano_no_autoriza(valor, señal):
    señales = {"alarma": False, "anomalia_presupuesto": False, señal: valor}
    with pytest.raises(ValueError):
        L.admitir({"corrida": {}, "ronda": {}}, TECHO,
                  {"usd_corrida": "0.20", "tokens_corrida": 400_000}, señales, "bedrock")


def test_dentro_del_tope_se_reserva_y_admite():
    d = _admitir()
    assert d["permitido"] is True and d["motivo"] == "reservado"
    assert d["reservado"] == {"usd": Decimal("0.0500"), "tokens": 100_000, "llamadas": 12}


def test_la_reserva_cuenta_contra_la_corrida_y_la_ronda():
    acumulado = {"corrida": {"usd": "0.1800", "tokens": 300_000}, "ronda": {"usd": "0", "tokens": 0}}
    d = _admitir(acumulado=acumulado)
    assert d["permitido"] is False and d["motivo"] == "tope_corrida"
    justo = {"corrida": {"usd": "0.1500", "tokens": 300_000}, "ronda": {"usd": "0", "tokens": 0}}
    assert _admitir(acumulado=justo)["permitido"] is True


def test_los_tokens_y_el_usd_se_reservan_por_separado():
    acumulado = {"corrida": {"usd": "0", "tokens": 350_000}, "ronda": {"usd": "0", "tokens": 0}}
    assert _admitir(acumulado=acumulado)["motivo"] == "tope_corrida"     # tokens alone overflow the run cap


def test_cada_señal_de_parada_detiene():
    for señal in ("alarma", "escritura_inesperada", "anomalia_presupuesto", "aviso_proveedor"):
        d = _admitir(señales={señal: True})
        assert d["permitido"] is False and d["motivo"] == señal


def test_en_modo_pagado_las_señales_faltantes_cierran():
    d = L.admitir(dict(BASE), TECHO, {"usd_corrida": "0.20", "tokens_corrida": 400_000}, {}, objetivo="bedrock")
    assert d["permitido"] is False and d["motivo"] == "estado_indisponible"
    señales = {"alarma": False, "anomalia_presupuesto": False, "aviso_proveedor": False}
    assert L.admitir(dict(BASE), TECHO, {"usd_corrida": "0.20", "tokens_corrida": 400_000},
                     señales, objetivo="bedrock")["permitido"] is True


def test_la_corrida_acumula_lo_ejecutado_y_la_observacion_de_un_caso():
    acumulado = dict(BASE)
    L.acumular(acumulado, {"usd": "0.0500", "tokens": 100_000})
    assert acumulado["corrida"] == {"usd": "0.0500", "tokens": 100_000}
    L.acumular(acumulado, {"usd": "0.0100", "tokens": 500})
    assert acumulado["corrida"] == {"usd": "0.0600", "tokens": 100_500}
    L.nueva_ronda(acumulado)
    assert acumulado["ronda"] == {"usd": "0", "tokens": 0}


@pytest.mark.parametrize("clave", ["corrida", "ronda"])
def test_acumuladores_invalidos_se_rechazan_independientemente(clave):
    acumulado = {"corrida": {}, "ronda": {}, clave: None}
    with pytest.raises(ValueError):
        L.admitir(acumulado, TECHO, {"usd_corrida": "1", "tokens_corrida": 100_000}, {})


@pytest.mark.parametrize("techo", [None, [], {"usd": "1"}, ["usd", "tokens", "llamadas"]])
def test_techo_exige_un_objeto_completo(techo):
    with pytest.raises(ValueError):
        L.admitir({"corrida": {}, "ronda": {}}, techo,
                  {"usd_corrida": "1", "tokens_corrida": 100_000}, {})


@pytest.mark.parametrize("gasto", [None, [], {"usd": "1"}, ["usd", "tokens"]])
def test_gasto_invalido_no_modifica_acumuladores(gasto):
    acumulado = {"corrida": {}, "ronda": {}}
    with pytest.raises(ValueError):
        L.acumular(acumulado, gasto)
    assert acumulado == {"corrida": {}, "ronda": {}}


def test_acumulador_vacio_empieza_en_cero():
    acumulado = {"corrida": {}, "ronda": {}}
    assert L.admitir(acumulado, TECHO,
                     {"usd_corrida": "0.0500", "tokens_corrida": 100_000}, {})["permitido"] is True
    L.acumular(acumulado, {"usd": "0.01", "tokens": 7})
    assert acumulado == {"corrida": {"usd": "0.01", "tokens": 7}, "ronda": {}}


def test_las_entradas_invalidas_se_rechazan():
    with pytest.raises(ValueError):
        _admitir(limites={"usd_corrida": 0.2, "tokens_corrida": 1})        # float USD: no binary arithmetic
    with pytest.raises(ValueError):
        _admitir(limites={"usd_corrida": "-1", "tokens_corrida": 1})       # negative cap
    with pytest.raises(ValueError):
        _admitir(techo={"usd": "0.05", "tokens": 1.5, "llamadas": 12})     # float tokens
    with pytest.raises(ValueError):
        _admitir(techo={"usd": "0.05", "tokens": 100_000, "llamadas": True})   # bool is not a count
