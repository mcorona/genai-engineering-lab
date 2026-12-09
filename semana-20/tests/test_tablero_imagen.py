"""Week 20, activity 9 (ADR 0021 §6): the dashboard images during the run, read-only, without AWS (a fake client)."""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]
spec = importlib.util.spec_from_file_location("tablero_imagen", S20 / "tablero" / "imagen.py")
I = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = I
spec.loader.exec_module(I)

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
AHORA = datetime(2026, 12, 9, 16, 0, tzinfo=timezone.utc)
SORT_BEDROCK = "SORT(SEARCH('{AWS/Bedrock,ModelId} MetricName=\"Invocations\"', 'Sum', 300), SUM, DESC, 3)"


def _cuerpo(*expresiones):
    metricas = [["LegacyBridge", "CostoUSD", "Ruta", "fija", {"stat": "p50"}]]
    metricas += [[{"expression": e, "id": "e"}] for e in expresiones]
    return {"widgets": [
        {"type": "metric", "x": 12, "y": 0, "width": 12, "height": 6,
         "properties": {"title": "Tokens per query (average)", "metrics": metricas[:1], "region": "us-east-1"}},
        {"type": "metric", "x": 0, "y": 6, "width": 12, "height": 6,
         "properties": {"title": "Cost per query (USD), p50 and p95 by route", "metrics": metricas, "region": "us-east-1"}},
        {"type": "text", "x": 12, "y": 6, "width": 6, "height": 6, "properties": {"title": "Budget", "markdown": "x"}},
        {"type": "custom", "x": 18, "y": 6, "width": 6, "height": 6, "properties": {"endpoint": "arn"}},
        {"type": "alarm", "x": 0, "y": 12, "width": 24, "height": 4, "properties": {"alarms": []}}]}


class CloudWatch:
    def __init__(self, cuerpo, imagen=PNG):
        self.cuerpo, self.imagen, self.pedidas = cuerpo, imagen, []

    def get_dashboard(self, DashboardName):
        assert DashboardName == "semana19-tablero"
        return {"DashboardBody": json.dumps(self.cuerpo), "DashboardArn": "arn:aws:cloudwatch::123456789012:dashboard/x"}

    def get_metric_widget_image(self, MetricWidget, OutputFormat):
        assert OutputFormat == "png"
        self.pedidas.append(json.loads(MetricWidget))
        return {"MetricWidgetImage": self.imagen}


def _capturar(cw, carpeta, si=True, desde="2026-12-09T15:00:00Z", hasta=None, momento="mitad"):
    return I.capturar(cw, momento=momento, desde=desde, hasta=hasta, carpeta=carpeta, si=si, ahora=AHORA)


def test_dibuja_solo_los_widgets_de_metricas_en_orden_y_en_la_ventana(tmp_path):
    cw = CloudWatch(_cuerpo(SORT_BEDROCK))
    r = _capturar(cw, tmp_path)
    # reading order: row by row (y), then left to right (x)
    assert [p["title"] for p in cw.pedidas] == ["Tokens per query (average)", "Cost per query (USD), p50 and p95 by route"]
    assert {(p["start"], p["end"], p["timezone"]) for p in cw.pedidas} == {("2026-12-09T15:00:00Z", "2026-12-09T16:00:00Z", "+0000")}
    assert r["archivos"] == ["mitad/01-tokens-per-query-average.png", "mitad/02-cost-per-query-usd-p50-and-p95-by-route.png"]
    assert (tmp_path / r["archivos"][0]).read_bytes() == PNG


def test_el_costo_sale_de_las_metricas_del_tablero_desplegado(tmp_path):
    r = _capturar(CloudWatch(_cuerpo(SORT_BEDROCK)), tmp_path, si=False)
    assert r["metricas"] == 1 + 3 + 1   # one row and the SORT(SEARCH) at its 3 series, and the other widget's row
    assert r["usd"] == pytest.approx(5 * 0.02 / 1000)


def test_la_simulacion_no_pide_imagenes_ni_escribe(tmp_path):
    cw = CloudWatch(_cuerpo())
    _capturar(cw, tmp_path, si=False)
    assert cw.pedidas == [] and list(tmp_path.iterdir()) == []


def test_una_busqueda_sin_tope_desplegada_detiene_antes_de_cobrar(tmp_path):
    """The SEARCH fix of #443 must be deployed: an unbounded SEARCH could bill any number of series."""
    cw = CloudWatch(_cuerpo("SEARCH('{AWS/Bedrock,ModelId} MetricName=\"Invocations\"', 'Sum', 300)"))
    with pytest.raises(SystemExit, match="no image is requested"):
        _capturar(cw, tmp_path)
    assert cw.pedidas == []


def test_pasarse_del_tope_detiene_antes_de_cobrar(tmp_path, monkeypatch):
    monkeypatch.setattr(I, "TOPE_USD", 0.00009)   # 5 metrics cost 0.0001 USD
    cw = CloudWatch(_cuerpo(SORT_BEDROCK))
    with pytest.raises(SystemExit, match="cap"):
        _capturar(cw, tmp_path)
    assert cw.pedidas == []


@pytest.mark.parametrize("momento, desde, hasta", [
    ("otro", "2026-12-09T15:00:00Z", None),                       # not an allowed moment (it names the folder)
    ("../x", "2026-12-09T15:00:00Z", None),
    ("mitad", "2026-12-09T15:00:00", None),                       # no UTC designator
    ("mitad", "2026-12-09T15:00:00-06:00", None),
    ("mitad", "2026-12-09T16:30:00Z", None),                      # after now
    ("mitad", "2026-12-09T15:00:00Z", "2026-12-09T17:00:00Z"),    # ends after now
    ("mitad", "2026-12-09T15:00:00Z", "2026-12-09T14:00:00Z"),    # end before start
    ("mitad", "2026-12-09T08:00:00Z", None),                      # longer than the run's window
])
def test_un_momento_o_una_ventana_invalidos_se_rechazan(tmp_path, momento, desde, hasta):
    cw = CloudWatch(_cuerpo())
    with pytest.raises(SystemExit):
        _capturar(cw, tmp_path, desde=desde, hasta=hasta, momento=momento)
    assert cw.pedidas == []


def test_no_sobrescribe_un_momento_ya_capturado(tmp_path):
    _capturar(CloudWatch(_cuerpo()), tmp_path)
    cw = CloudWatch(_cuerpo())
    with pytest.raises(SystemExit, match="already"):
        _capturar(cw, tmp_path)
    assert cw.pedidas == []


def test_una_respuesta_que_no_es_png_no_se_guarda(tmp_path):
    with pytest.raises(SystemExit, match="PNG"):
        _capturar(CloudWatch(_cuerpo(), imagen=b"<html>error</html>"), tmp_path)
    assert not any(tmp_path.rglob("*.png"))


def test_el_registro_no_lleva_la_cuenta(tmp_path):
    r = _capturar(CloudWatch(_cuerpo()), tmp_path)
    texto = (tmp_path / "mitad" / "imagenes.json").read_text(encoding="utf-8")
    assert json.loads(texto) == r and "123456789012" not in texto
