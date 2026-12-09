"""Week 20, activity 9: the dashboard's budget forecast widget (option c, Manuel's choice of 2026-12-08). Offline, $0:
the Budgets client is a fake."""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
RUTA = S19 / "control" / "pronostico_presupuesto.py"
spec = importlib.util.spec_from_file_location("pronostico_presupuesto", RUTA)
P = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = P
spec.loader.exec_module(P)

CUENTA = "123456789012"   # a fake account id: the widget must never show it
ARN = f"arn:aws:lambda:us-east-1:{CUENTA}:function:semana19-pronostico-presupuesto"


class Contexto:
    invoked_function_arn = ARN


class Budgets:
    def __init__(self, respuesta=None, error=None):
        self.respuesta, self.error, self.llamadas = respuesta, error, []

    def describe_budget(self, **kw):
        self.llamadas.append(kw)
        if self.error:
            raise self.error
        return self.respuesta


def _presupuesto(real="3.21", pronostico="12.3456", limite="50.0", unidad="USD"):
    calculado = {"ActualSpend": {"Amount": real, "Unit": unidad}}
    if pronostico is not None:
        calculado["ForecastedSpend"] = {"Amount": pronostico, "Unit": unidad}
    return {"Budget": {"BudgetName": "semana19", "BudgetLimit": {"Amount": limite, "Unit": unidad},
                       "CalculatedSpend": calculado}}


def _evento():
    return {"widgetContext": {"accountId": CUENTA, "dashboardName": "semana19-tablero"}}


@pytest.fixture
def cliente(monkeypatch):
    def poner(**kw):
        c = Budgets(**kw)
        monkeypatch.setattr(P, "_budgets", lambda: c)
        return c
    return poner


def test_muestra_limite_real_y_pronostico(cliente):
    c = cliente(respuesta=_presupuesto())
    md = P.handler(_evento(), Contexto())["markdown"]
    assert "| Limit | 50.00 USD |" in md and "| Actual | 3.21 USD |" in md and "| Forecast | 12.35 USD |" in md
    assert c.llamadas == [{"AccountId": CUENTA, "BudgetName": "semana19"}]   # the account from the function's ARN


def test_sin_pronostico_lo_dice(cliente):
    cliente(respuesta=_presupuesto(pronostico=None))
    assert "| Forecast | not available yet |" in P.handler(_evento(), Contexto())["markdown"]


@pytest.mark.parametrize("importe, unidad", [("abc", "USD"), ("1e400", "USD"), ("-1", "USD"), ("5", "<b>x</b>"),
                                             ("5", "EUR")])
def test_un_importe_raro_no_se_muestra(cliente, importe, unidad):
    cliente(respuesta=_presupuesto(real=importe, unidad=unidad))
    md = P.handler(_evento(), Contexto())["markdown"]
    assert "| Actual | not available yet |" in md and "<b>" not in md and "EUR" not in md


def test_nunca_devuelve_la_cuenta(cliente):
    cliente(respuesta=_presupuesto())
    md = P.handler(_evento(), Contexto())["markdown"]
    assert CUENTA not in md and not re.search(r"\d{12}", md)


def test_un_error_no_muestra_detalles(cliente):
    cliente(error=RuntimeError(f"AccessDenied for arn:aws:iam::{CUENTA}:role/x"))
    r = P.handler(_evento(), Contexto())
    assert r == {"markdown": "The budget could not be read."}


def test_describe_devuelve_la_documentacion_sin_llamar(cliente):
    c = cliente(respuesta=_presupuesto())
    assert P.handler({"describe": True}, Contexto()) == P.DOC
    assert c.llamadas == []


def test_cabe_en_codigo_inline_de_cloudformation():
    """The control stack has no assets: the code goes inline (ZipFile), at most 4,096 characters."""
    assert len(RUTA.read_text(encoding="utf-8")) < 4096
