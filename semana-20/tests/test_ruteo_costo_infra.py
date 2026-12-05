"""Week 20, activity 4: the one Cost Explorer call for the R0/R1 days, offline (a fake client, no AWS)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]
spec = importlib.util.spec_from_file_location("ruteo_costo_infra", S20 / "ruteo" / "costo_infra.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


def _g(componente, uso, usd):
    return {"Keys": [f"componente${componente}", uso], "Metrics": {"UnblendedCost": {"Amount": str(usd)}}}


RESP = {"ResultsByTime": [
    {"TimePeriod": {"Start": "2026-11-28", "End": "2026-11-29"}, "Estimated": False, "Groups": [
        _g("agente", "USE1-MP:USE1_InputTokenCount-Units", 0.5),
        _g("agente", "USE1-NovaLite-input-tokens", 0.01),
        _g("base", "USE1-VpcEndpoint-Hours", 0.12),
        _g("datos", "InstanceUsage:db.t4g.micro", 0.08)]},
    {"TimePeriod": {"Start": "2026-11-29", "End": "2026-11-30"}, "Estimated": True, "Groups": [
        _g("agente", "USE1-MP:USE1_OutputTokenCount-Units", 0.25),
        _g("", "us-east-1-KMS-Requests", 0.0),
        _g("base", "us-east-1-KMS-Keys", 0.004)]}]}


class Falso:
    def __init__(self, respuesta=RESP):
        self.llamadas = []
        self.respuesta = respuesta

    def get_cost_and_usage(self, **kw):
        self.llamadas.append(kw)
        return self.respuesta


def test_la_solicitud_cubre_los_dias_utc_de_r0_y_r1_por_componente_y_tipo_de_uso():
    s = C.solicitud()
    assert s["TimePeriod"] == {"Start": "2026-11-28", "End": "2026-11-30"}   # End exclusive: 11-28 and 11-29 UTC
    assert s["Granularity"] == "DAILY" and s["Metrics"] == ["UnblendedCost"]
    assert s["Filter"] == {"Tags": {"Key": "proyecto", "Values": ["semana19"]}}
    assert s["GroupBy"] == [{"Type": "TAG", "Key": "componente"}, {"Type": "DIMENSION", "Key": "USAGE_TYPE"}]


def test_separa_modelo_de_infraestructura_por_dia_y_componente():
    r = C.resumen(RESP)
    d28, d29 = r["dias"]
    assert d28["dia"] == "2026-11-28" and d28["estimado"] is False
    assert d28["modelo_usd"] == pytest.approx(0.51) and d28["infra_usd"] == pytest.approx(0.20)
    assert d28["infra_por_componente_usd"] == {"base": 0.12, "datos": 0.08}
    assert d29["modelo_usd"] == pytest.approx(0.25) and d29["infra_usd"] == pytest.approx(0.004)
    assert d29["infra_por_componente_usd"] == {"(sin etiqueta)": 0.0, "base": 0.004}
    assert r["total"] == {"modelo_usd": 0.76, "infra_usd": 0.204}


def test_la_llamada_queda_en_el_registro_antes_de_hacerse(tmp_path):
    registro = tmp_path / "llamadas.json"

    class Revisa(Falso):
        def get_cost_and_usage(self, **kw):
            assert len(json.loads(registro.read_text())) == 1   # recorded first
            return super().get_cost_and_usage(**kw)

    cliente = Revisa()
    C.correr(cliente, registro)
    assert cliente.llamadas == [C.solicitud()]
    assert json.loads(registro.read_text())[0]["operacion"] == "GetCostAndUsage"


def test_una_segunda_llamada_se_niega_sin_tocar_aws(tmp_path):
    registro = tmp_path / "llamadas.json"
    C.correr(Falso(), registro)
    otro = Falso()
    with pytest.raises(SystemExit, match="no further call"):
        C.correr(otro, registro)
    assert otro.llamadas == [] and len(json.loads(registro.read_text())) == 1


def _ventana(tmp_path, inicio="2026-11-28", fin="2026-11-30"):
    return C.Ventana(inicio, fin, tmp_path / "salida.json", tmp_path / "llamadas.json")


def test_la_simulacion_no_llama_ni_escribe(tmp_path, capsys):
    assert C.main([], ventana=_ventana(tmp_path)) == 0
    assert "Simulation" in capsys.readouterr().out
    assert not (tmp_path / "llamadas.json").exists() and not (tmp_path / "salida.json").exists()


def test_con_si_escribe_el_resumen(tmp_path):
    assert C.main(["--si"], cliente=Falso(), ventana=_ventana(tmp_path)) == 0
    assert json.loads((tmp_path / "salida.json").read_text())["total"]["infra_usd"] == pytest.approx(0.204)


def test_no_escribe_un_numero_de_cuenta(tmp_path):
    """The account ID must not reach the repository: a 12-digit run anywhere in the result is refused."""
    con_cuenta = {"ResultsByTime": [{"TimePeriod": {"Start": "2026-11-28"}, "Estimated": False,
                                     "Groups": [_g("base", "arn:aws:kms:us-east-1:123456789012:key", 0.1)]}]}
    salida = tmp_path / "salida.json"
    with pytest.raises(SystemExit, match="12-digit"):
        C.escribir(C.resumen(con_cuenta), salida)
    assert not salida.exists()
    C.escribir(C.resumen(RESP), salida)
    assert salida.exists()


def test_otra_ventana_pide_sus_dias_y_lleva_su_propio_registro(tmp_path):
    """Activity 5 reuses the script with its own day, ledger and result; R1's ledger does not count against it."""
    v = _ventana(tmp_path, "2026-11-30", "2026-12-01")
    assert C.solicitud(v)["TimePeriod"] == {"Start": "2026-11-30", "End": "2026-12-01"}
    assert C.solicitud(v)["Filter"] == C.solicitud()["Filter"] and C.solicitud(v)["GroupBy"] == C.solicitud()["GroupBy"]
    cliente = Falso()
    assert C.main(["--si"], cliente=cliente, ventana=v) == 0
    assert cliente.llamadas == [C.solicitud(v)]
    assert json.loads(v.salida.read_text())["solicitud"]["TimePeriod"]["Start"] == "2026-11-30"
    with pytest.raises(SystemExit, match="no further call"):
        C.main(["--si"], cliente=Falso(), ventana=v)


def test_el_lote_usa_el_30_de_noviembre_utc():
    spec_l = importlib.util.spec_from_file_location("lote_cost_explorer", S20 / "lote" / "cost_explorer.py")
    L = importlib.util.module_from_spec(spec_l)
    spec_l.loader.exec_module(L)
    assert (L.VENTANA.inicio, L.VENTANA.fin) == ("2026-11-30", "2026-12-01")
    assert L.VENTANA.registro.name == "cost_explorer_llamadas.json" and L.VENTANA.registro.parent.name == "lote"
    assert L.VENTANA.salida != C.R1.salida and L.VENTANA.registro != C.R1.registro
