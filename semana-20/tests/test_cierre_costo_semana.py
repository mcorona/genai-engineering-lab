"""Week 20, activity 10, step 4: the week's one Cost Explorer call, offline (a fake client, no AWS)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]
spec = importlib.util.spec_from_file_location("cierre_costo_semana", S20 / "cierre" / "costo_semana.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


def _g(servicio, tipo, usd):
    return {"Keys": [servicio, tipo], "Metrics": {"UnblendedCost": {"Amount": str(usd)}}}


RESP = {"ResultsByTime": [
    {"TimePeriod": {"Start": "2026-11-24", "End": "2026-12-01"}, "Estimated": False, "Groups": [
        _g("Claude Haiku 4.5 (Amazon Bedrock Edition)", "Usage", 2.5), _g("Amazon Virtual Private Cloud", "Usage", 1.0),
        _g("Claude Haiku 4.5 (Amazon Bedrock Edition)", "Credit", -2.5), _g("Amazon Virtual Private Cloud", "Credit", -1.0)]},
    {"TimePeriod": {"Start": "2026-12-01", "End": "2026-12-11"}, "Estimated": True, "Groups": [
        _g("Amazon Virtual Private Cloud", "Usage", 0.5), _g("Amazon Virtual Private Cloud", "Credit", -0.5)]}]}


class Falso:
    def __init__(self, respuesta=RESP):
        self.pedidos, self.respuesta = [], respuesta

    def get_cost_and_usage(self, **kw):
        self.pedidos.append(kw)
        return self.respuesta


def test_the_call_covers_week_20_by_service_and_record_type_with_no_tag_filter():
    s = C.solicitud()
    assert s["TimePeriod"] == {"Start": "2026-11-24", "End": "2026-12-11"}
    assert s["Granularity"] == "MONTHLY" and "Filter" not in s
    assert [g["Key"] for g in s["GroupBy"]] == ["SERVICE", "RECORD_TYPE"]


def test_the_window_starts_where_week_19s_ended_so_no_day_is_counted_twice():
    assert C.INICIO == C.S19.FIN


def test_gross_credits_and_net_over_both_months(tmp_path):
    f = Falso()
    r = C.correr(f, tmp_path / "llamadas.json")
    assert f.pedidos == [C.solicitud()]
    assert r["periodo"] == {"inicio": "2026-11-24", "fin_exclusivo": "2026-12-11"}
    assert r["bruto_usd"] == pytest.approx(4.0) and r["neto_usd"] == pytest.approx(0.0)
    assert r["otros_tipos_usd"] == {"Credit": pytest.approx(-4.0)}
    assert r["estimado"] == [False, True]


def test_one_call_recorded_before_it_is_made_and_no_second(tmp_path):
    registro = tmp_path / "llamadas.json"
    f = Falso()
    C.correr(f, registro)
    assert len(f.pedidos) == 1 and len(json.loads(registro.read_text())) == 1
    otro = Falso()
    with pytest.raises(SystemExit):
        C.correr(otro, registro)
    assert otro.pedidos == []


def test_a_result_holding_an_account_id_is_not_written(tmp_path):
    salida = tmp_path / "costo_semana.json"
    with pytest.raises(ValueError):
        C.escribir({"bruto_usd": 1.0, "nota": "arn:aws:iam::123456789012:role/x"}, salida)
    assert not salida.exists()
    C.escribir({"bruto_usd": 1.0}, salida)
    assert json.loads(salida.read_text()) == {"bruto_usd": 1.0}


def test_the_simulation_makes_no_call(capsys):
    assert C.main([], cliente=Falso(respuesta=None)) == 0
    assert "Simulation" in capsys.readouterr().out
