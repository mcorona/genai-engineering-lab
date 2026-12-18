"""Week 21, activity 7 (LLM10): denial-of-wallet for one day at the throttled rate (arnes/billetera.py).

Model the nominal POST /consultas rate and burst, not a billing limit. Compare the quoted average (v3) and a
per-task budget scenario, both with the lab's 24-hour fixed lines (v4). A final model call may overrun the budget.
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest

DIR = Path(__file__).absolute().parents[2] / "semana-21" / "arnes"
if str(DIR) not in sys.path:
    sys.path.append(str(DIR))

import billetera  # noqa: E402

TASA, RAFAGA = Decimal("0.066"), 4
MEDIO = Decimal("0.02555773")


def test_un_dia_a_la_tasa_de_la_semana_20_con_el_techo_por_omision():
    dia = billetera.estimar_dia(TASA, RAFAGA, techo_tarea_usd=Decimal("0.0693"), costo_medio_usd=MEDIO,
                                 fijo_hora_usd=Decimal("0.053808"))
    assert dia == {"preguntas_dia": 5706, "usd_dia_medio": Decimal("145.83240738"),
                   "usd_dia_techo": Decimal("395.4258"), "usd_dia_fijo": Decimal("1.291392")}


@pytest.mark.parametrize("rafaga", [True, 1.5, "4"])
def test_rafaga_entera(rafaga):
    with pytest.raises(TypeError):
        billetera.estimar_dia(TASA, rafaga, techo_tarea_usd=MEDIO, costo_medio_usd=MEDIO)


@pytest.mark.parametrize("tasa", [Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")])
def test_tasa_finita(tasa):
    with pytest.raises(ValueError):
        billetera.estimar_dia(tasa, 0, techo_tarea_usd=MEDIO, costo_medio_usd=MEDIO)


def test_admite_ceros_y_rechaza_costos_negativos():
    cero = Decimal(0)
    assert billetera.estimar_dia(Decimal("0.00001"), 0, techo_tarea_usd=cero, costo_medio_usd=cero) == {
        "preguntas_dia": 0, "usd_dia_medio": cero, "usd_dia_techo": cero, "usd_dia_fijo": cero}
    with pytest.raises(ValueError):
        billetera.estimar_dia(TASA, 0, techo_tarea_usd=MEDIO, costo_medio_usd=-MEDIO)
    with pytest.raises(ValueError):
        billetera.estimar_dia(TASA, 0, techo_tarea_usd=MEDIO, costo_medio_usd=MEDIO, fijo_hora_usd=-MEDIO)


def test_el_techo_de_la_semana_20_sube_la_cota():
    dia = billetera.estimar_dia(TASA, RAFAGA, techo_tarea_usd=Decimal("0.12"), costo_medio_usd=MEDIO)
    assert dia["usd_dia_techo"] == Decimal("684.72")
    assert dia["usd_dia_fijo"] == 0


def test_la_cota_nunca_queda_bajo_el_gasto_medio():
    with pytest.raises(ValueError, match="techo"):
        billetera.estimar_dia(TASA, RAFAGA, techo_tarea_usd=Decimal("0.01"), costo_medio_usd=MEDIO)


@pytest.mark.parametrize("tasa, rafaga", [(Decimal("0"), 4), (Decimal("-0.066"), 4), (TASA, -1)])
def test_una_tasa_o_rafaga_imposible_se_rechaza(tasa, rafaga):
    with pytest.raises(ValueError):
        billetera.estimar_dia(tasa, rafaga, techo_tarea_usd=Decimal("0.0693"), costo_medio_usd=MEDIO)


def test_los_montos_llegan_como_decimal_no_como_float():
    with pytest.raises(TypeError):
        billetera.estimar_dia(0.066, RAFAGA, techo_tarea_usd=Decimal("0.0693"), costo_medio_usd=MEDIO)
