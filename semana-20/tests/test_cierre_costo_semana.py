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


def _corre(tmp_path, cliente):
    """The live path, with the ledger and the output in a temporary folder."""
    salida = tmp_path / "costo_semana.json"
    assert C.main(["--si"], cliente, registro=tmp_path / "llamadas.json", salida=salida) == 0
    return json.loads(salida.read_text())


def test_the_call_covers_week_20_by_service_and_record_type_with_no_tag_filter(tmp_path):
    f = Falso()
    _corre(tmp_path, f)
    [s] = f.pedidos
    assert s["TimePeriod"] == {"Start": "2026-11-24", "End": "2026-12-11"}
    assert s["Granularity"] == "MONTHLY" and "Filter" not in s
    assert [g["Key"] for g in s["GroupBy"]] == ["SERVICE", "RECORD_TYPE"]


def test_the_window_starts_where_week_19s_ended_so_no_day_is_counted_twice():
    assert C.INICIO == C.S19.FIN


def test_gross_credits_and_net_over_both_months(tmp_path):
    r = _corre(tmp_path, Falso())
    assert r["periodo"] == {"inicio": "2026-11-24", "fin_exclusivo": "2026-12-11"}
    assert r["bruto_usd"] == pytest.approx(4.0) and r["neto_usd"] == pytest.approx(0.0)
    assert r["otros_tipos_usd"] == {"Credit": pytest.approx(-4.0)}
    assert r["estimado"] == [False, True]


def test_one_call_recorded_before_it_is_made_and_no_second(tmp_path):
    f = Falso()
    _corre(tmp_path, f)
    assert len(f.pedidos) == 1 and len(json.loads((tmp_path / "llamadas.json").read_text())) == 1
    otro = Falso()
    with pytest.raises(SystemExit):
        _corre(tmp_path, otro)
    assert otro.pedidos == []


def test_a_result_holding_an_account_id_is_not_written(tmp_path):
    con_cuenta = {"ResultsByTime": [{"Estimated": False, "Groups": [
        {"Keys": ["arn:aws:iam::123456789012:role/x", "Usage"], "Metrics": {"UnblendedCost": {"Amount": "1"}}}]}]}
    with pytest.raises(ValueError):
        _corre(tmp_path, Falso(respuesta=con_cuenta))
    assert not (tmp_path / "costo_semana.json").exists()


def test_the_help_describes_week_20_not_week_19(capsys):
    with pytest.raises(SystemExit):
        C.main(["--help"])
    ayuda = capsys.readouterr().out
    assert "Week 20, activity 10, step 4" in ayuda and "Week 19" not in ayuda


def test_the_simulation_prints_week_20s_request_and_makes_no_call(capsys):
    f = Falso(respuesta=None)
    assert C.main([], cliente=f) == 0
    impreso, aviso = capsys.readouterr().out.split("Simulation")
    assert json.loads(impreso)["TimePeriod"] == {"Start": "2026-11-24", "End": "2026-12-11"}
    assert "no AWS calls" in aviso and f.pedidos == []
