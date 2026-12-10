"""Week 19, activity 10, step 5: the week's Cost Explorer script, offline (a fake client)."""
import importlib.util
import json
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("costo_semana", S19 / "costos" / "costo_semana.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

RESP = {"ResultsByTime": [{"TimePeriod": {"Start": "2026-11-13"}, "Estimated": True, "Groups": [
    {"Keys": ["Amazon Bedrock", "Usage"], "Metrics": {"UnblendedCost": {"Amount": "3.5"}}},
    {"Keys": ["Amazon Relational Database Service", "Usage"], "Metrics": {"UnblendedCost": {"Amount": "1.25"}}},
    {"Keys": ["Amazon Bedrock", "Credit"], "Metrics": {"UnblendedCost": {"Amount": "-3.5"}}},
    {"Keys": ["Amazon Relational Database Service", "Credit"], "Metrics": {"UnblendedCost": {"Amount": "-1.25"}}}]}]}


class Falso:
    def __init__(self):
        self.n = 0

    def get_cost_and_usage(self, **kw):
        self.n += 1
        assert kw == C.solicitud()
        return RESP


def test_la_solicitud_cubre_la_semana_por_servicio_y_tipo_sin_filtro_de_etiqueta():
    s = C.solicitud()
    assert s["TimePeriod"] == {"Start": "2026-11-13", "End": "2026-11-24"}
    assert s["Granularity"] == "MONTHLY" and "Filter" not in s
    assert [g["Key"] for g in s["GroupBy"]] == ["SERVICE", "RECORD_TYPE"]


def test_bruto_creditos_y_neto():
    r = C.resumen(RESP)
    assert r["bruto_usd"] == pytest.approx(4.75)
    assert r["otros_tipos_usd"] == {"Credit": -4.75}
    assert r["neto_usd"] == pytest.approx(0.0)
    assert list(r["uso_por_servicio_usd"])[0] == "Amazon Bedrock"
    assert r["estimado"] == [True]
    assert r["periodo"] == {"inicio": "2026-11-13", "fin_exclusivo": "2026-11-24"}


def test_otra_semana_lleva_su_propia_ventana():
    # Week 20, activity 10 reuses this summary for its own window; week 19's stays the default.
    s = C.solicitud("2026-11-24", "2026-12-11")
    assert s["TimePeriod"] == {"Start": "2026-11-24", "End": "2026-12-11"}
    assert [g["Key"] for g in s["GroupBy"]] == ["SERVICE", "RECORD_TYPE"] and "Filter" not in s
    r = C.resumen(RESP, "2026-11-24", "2026-12-11")
    assert r["periodo"] == {"inicio": "2026-11-24", "fin_exclusivo": "2026-12-11"}
    assert r["bruto_usd"] == pytest.approx(4.75) and r["neto_usd"] == pytest.approx(0.0)


def test_una_sola_llamada_registrada_antes(tmp_path):
    reg = tmp_path / "llamadas.json"
    f = Falso()
    C.correr(f, reg)
    assert f.n == 1 and len(json.loads(reg.read_text())) == 1
    with pytest.raises(SystemExit):
        C.correr(Falso(), reg)


def test_simulacion_no_llama(capsys):
    assert C.main([]) == 0
    assert "Simulation" in capsys.readouterr().out


class Grabador:
    """A fake client that records each request and answers with `respuesta`."""

    def __init__(self, respuesta=RESP):
        self.pedidos, self.respuesta = [], respuesta

    def get_cost_and_usage(self, **kw):
        self.pedidos.append(kw)
        return self.respuesta


def test_main_corre_otra_semana_con_su_ventana_su_registro_y_su_salida(tmp_path):
    # Week 20, activity 10 runs this main over its own window and its own files.
    reg, salida = tmp_path / "llamadas.json", tmp_path / "costo_semana.json"
    semana_20 = {"inicio": "2026-11-24", "fin": "2026-12-11", "registro": reg, "salida": salida}
    f = Grabador()
    assert C.main(["--si"], f, **semana_20) == 0
    assert [p["TimePeriod"] for p in f.pedidos] == [{"Start": "2026-11-24", "End": "2026-12-11"}]
    r = json.loads(salida.read_text())
    assert r["periodo"] == {"inicio": "2026-11-24", "fin_exclusivo": "2026-12-11"}
    assert r["bruto_usd"] == pytest.approx(4.75) and r["neto_usd"] == pytest.approx(0.0)
    assert len(json.loads(reg.read_text())) == 1
    otro = Grabador()
    with pytest.raises(SystemExit):
        C.main(["--si"], otro, **semana_20)
    assert otro.pedidos == []


def test_main_no_escribe_un_resultado_con_un_id_de_cuenta(tmp_path):
    # An account ID must not reach the repository, whatever Cost Explorer answers.
    con_cuenta = {"ResultsByTime": [{"Estimated": False, "Groups": [
        {"Keys": ["arn:aws:iam::123456789012:root", "Usage"], "Metrics": {"UnblendedCost": {"Amount": "1"}}}]}]}
    salida = tmp_path / "costo_semana.json"
    with pytest.raises(ValueError):
        C.main(["--si"], Grabador(con_cuenta), registro=tmp_path / "llamadas.json", salida=salida)
    assert not salida.exists()


def test_main_escribe_tal_cual_un_nombre_de_servicio_no_ascii(tmp_path):
    # A Marketplace product name can carry non-ASCII text; the file keeps it readable, not as \u escapes.
    con_marca = {"ResultsByTime": [{"Estimated": False, "Groups": [
        {"Keys": ["Example Product™ (AWS Marketplace)", "Usage"], "Metrics": {"UnblendedCost": {"Amount": "1"}}}]}]}
    salida = tmp_path / "costo_semana.json"
    assert C.main(["--si"], Grabador(con_marca), registro=tmp_path / "llamadas.json", salida=salida) == 0
    assert "Example Product™ (AWS Marketplace)" in salida.read_text(encoding="utf-8")
