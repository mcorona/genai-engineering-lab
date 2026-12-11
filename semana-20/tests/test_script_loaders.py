"""Repository loaders and CLI dispatch: local files, fake cloud and database boundaries."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

S20 = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(S20.parent / "semana-19"))
from comun.cargar import cargar  # noqa: E402


@pytest.fixture(params=["cache", "optimizado"])
def script(request):
    return cargar(f"loader_test_{request.param}", S20 / request.param / "corrida.py")


def test_attribution_loads_a_fresh_baseline_with_its_own_name():
    attribution = cargar("loader_test_attribution", S20 / "atribucion" / "corrida.py")
    baseline = attribution._linea_base()
    assert Path(baseline.__file__) == S20 / "linea_base" / "corrida.py"
    assert baseline.__name__ == "corrida_linea_base"
    assert baseline is not attribution._linea_base()
    assert baseline.CORREGIDA.tope_usd == 2.5


@pytest.mark.parametrize("variant", ["r0_local", "r3_local"])
def test_local_run_refuses_an_external_eval_before_starting_it(variant, monkeypatch, tmp_path):
    script = cargar(f"loader_boundary_{variant}", S20 / "ruteo" / f"{variant}.py")
    monkeypatch.setattr(script, "S17", tmp_path)
    with pytest.raises(ValueError, match="not a Python file of this repository"):
        script.correr(False, None)


@pytest.fixture
def cli(script, monkeypatch, tmp_path):
    """Keep real module loading and configuration; replace the cloud-facing baseline methods."""
    baseline = script.linea_base()
    writer = Mock(return_value="synthetic-output.json")
    evaluation = SimpleNamespace(escribir=writer, regla_semana10=Mock())
    monkeypatch.setattr(baseline, "_eval_aws", lambda: evaluation)
    dispatch = Mock(return_value=7)
    monkeypatch.setattr(baseline, "main", dispatch)
    monkeypatch.setattr(script, "linea_base", lambda: baseline)
    monkeypatch.setattr(script, "SALIDA", tmp_path)
    monkeypatch.setattr(script, "DETALLE", tmp_path / "detail.jsonl")
    (tmp_path / "crudo_eval.json").write_text(json.dumps({"fecha": "2026-11-24"}), encoding="utf-8")
    return SimpleNamespace(script=script, baseline=baseline, writer=writer, dispatch=dispatch, root=tmp_path)


@pytest.mark.parametrize("act", [False, True])
def test_cost_cli_loads_attribution_and_only_calls_the_fake_cloud_when_requested(cli, monkeypatch, capsys, act):
    import boto3

    client = Mock()
    client.get_cost_and_usage.return_value = {"ResultsByTime": [{"Groups": [
        {"Keys": ["model", "tokens"], "Metrics": {"UnblendedCost": {"Amount": "0.125"}}}]}]}
    session = Mock()
    session.return_value.client.return_value = client
    monkeypatch.setattr(boto3, "Session", session)
    monkeypatch.setenv("S19_PERFIL", "offline-test")
    assert cli.script.main(["--cost-explorer"] + (["--si"] if act else [])) == 0
    expected = {"Start": "2026-11-24", "End": "2026-11-25"}
    if act:
        session.assert_called_once_with(profile_name="offline-test")
        session.return_value.client.assert_called_once_with("ce", region_name="us-east-1")
        assert client.get_cost_and_usage.call_args.kwargs["TimePeriod"] == expected
        args, kwargs = cli.writer.call_args
        assert args[0] == "cost_explorer.json"
        assert args[1]["grupos"] == [{"claves": ["model", "tokens"], "usd": 0.125}]
        assert kwargs == {"carpeta": cli.root}
    else:
        session.assert_not_called()
        cli.writer.assert_not_called()
        output = capsys.readouterr().out
        request = json.JSONDecoder().raw_decode(output)[0]
        assert request["TimePeriod"] == expected
        assert request["Granularity"] == "DAILY"
        assert "Simulation: no AWS calls" in output
    cli.dispatch.assert_not_called()


@pytest.mark.parametrize("args, forwarded", [([], []), (["--si"], ["--si"]), (["--informe"], ["--informe"])])
def test_cli_without_detail_returns_the_baseline_status(cli, args, forwarded):
    assert cli.script.main(args) == 7
    call = cli.dispatch.call_args
    assert call.args == (forwarded,)
    assert call.kwargs["corrida"].salida == cli.root
    cli.writer.assert_not_called()


@pytest.mark.parametrize("args", [["--si"], ["--informe"]])
def test_cli_with_detail_writes_the_comparison(cli, monkeypatch, args):
    script = cli.script
    for attribute in ("DETALLE", "DETALLE_CORREGIDA", "DETALLE_CACHE"):
        if hasattr(script, attribute):
            path = cli.root / f"{attribute}.jsonl"
            path.write_text('{"id": "synthetic"}\n', encoding="utf-8")
            monkeypatch.setattr(script, attribute, path)
    prediction = cli.root / "prediction.json"
    prediction.write_text(json.dumps({"por_consulta": {"central": "synthetic", "escenarios": {
        "synthetic": {"con_calentamiento_usd": 0.22}}}}), encoding="utf-8")
    monkeypatch.setattr(script, "PREDICCION", prediction)
    (cli.root / "crudo_eval.json").write_text(
        json.dumps({"resumen": {"comparacion": {"regression": False}, "trayectoria": {}, "latencia": {}}}),
        encoding="utf-8")
    compare = Mock(return_value={"checked": True})
    monkeypatch.setattr(script, "comparar", compare)
    assert script.main(args) == 7
    compare.assert_called_once()
    assert compare.call_args.args[0] == [{"id": "synthetic"}]
    cli.writer.assert_called_once()
    name, result = cli.writer.call_args.args
    assert name == script.COMPARACION.name
    assert result["checked"] is True
    key = "regla_semana_10" if script.__name__.endswith("cache") else "regla_semana10_vs_semana17"
    assert result[key] == {"regression": False}


def test_readiness_loads_a_fresh_week_19_module_for_its_session_helper():
    readiness = cargar("loader_test_readiness", S20 / "preparar" / "verificar_entorno.py")
    week19 = readiness._semana19()
    assert Path(week19.__file__) == S20.parent / "semana-19" / "preparar" / "verificar_entorno.py"
    assert week19.__name__ == "verificar_entorno_s19" and "verificar_entorno_s19" not in sys.modules
    assert callable(week19.sesion) and week19 is not readiness._semana19()


def test_baseline_check_takes_the_hand_off_from_the_readiness_module(monkeypatch, tmp_path):
    check = cargar("loader_test_baseline_check", S20 / "linea_base" / "verificar.py")
    monkeypatch.setattr(check, "SALIDA", tmp_path / "verificacion.json")
    # Its week 13 import would leave semana-13's `agente` in sys.modules for every later test.
    monkeypatch.setattr(check, "prefijo_cacheable", lambda: {"alcanza": None})
    status = check.main()
    report = json.loads((tmp_path / "verificacion.json").read_text(encoding="utf-8"))
    readiness = cargar("loader_test_readiness_hand_off", S20 / "preparar" / "verificar_entorno.py")
    assert report["traspaso"] == readiness.traspaso() and all(report["traspaso"].values())
    assert status == (0 if report["ok"] else 1)


def test_traces_load_a_fresh_approval_module_for_the_live_questions():
    traces = cargar("loader_test_traces", S20 / "trazas" / "en_vivo.py")
    approval = traces._aprobacion()
    assert Path(approval.__file__) == S20.parent / "semana-19" / "eval" / "aprobacion_e2e.py"
    assert approval.__name__ == "aprobacion_e2e_trazas" and callable(approval.elegir_skus)
    assert approval is not traces._aprobacion()


BATCH_HELPERS = ("lote_construir", "lote_salida", "lote_costo", "lote_calidad", "lote_on_demand")


@pytest.fixture
def batch_helpers():
    """The batch helpers' sys.modules entries: cleared for the test, put back as they were after it."""
    before = {name: sys.modules.pop(name, None) for name in BATCH_HELPERS}
    yield
    for name, module in before.items():
        if module is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = module


@pytest.mark.parametrize("script, aliases", [
    ("correr.py", {"C": "lote_construir", "S": "lote_salida", "costo": "lote_costo"}),
    ("on_demand.py", {"S": "lote_salida"}),
])
def test_batch_runs_register_a_fresh_copy_of_their_helpers_on_every_load(batch_helpers, script, aliases):
    first = cargar("loader_test_batch_first", S20 / "lote" / script)
    second = cargar("loader_test_batch_second", S20 / "lote" / script)
    for alias, name in aliases.items():
        assert getattr(first, alias) is not getattr(second, alias)
        assert sys.modules[name] is getattr(second, alias)
        assert Path(sys.modules[name].__file__) == S20 / "lote" / f"{name.removeprefix('lote_')}.py"


@pytest.mark.parametrize("script, aliases", [
    ("publicar.py", {"C": "lote_construir", "S": "lote_salida", "Q": "lote_calidad", "OD": "lote_on_demand",
                     "costo": "lote_costo"}),
    ("juez.py", {"C": "lote_construir", "S": "lote_salida", "Q": "lote_calidad", "OD": "lote_on_demand"}),
])
def test_publishing_and_the_judge_reuse_the_batch_helpers_already_loaded(batch_helpers, script, aliases):
    for name in BATCH_HELPERS:
        cargar(name, S20 / "lote" / f"{name.removeprefix('lote_')}.py", registrar=True)
    held = {name: sys.modules[name] for name in BATCH_HELPERS}
    module = cargar("loader_test_batch_reuse", S20 / "lote" / script)
    for alias, name in aliases.items():
        assert getattr(module, alias) is held[name]


def test_on_demand_cli_without_yes_only_simulates_with_fresh_helpers(batch_helpers, monkeypatch, capsys):
    on_demand = cargar("loader_test_on_demand_cli", S20 / "lote" / "on_demand.py")
    monkeypatch.setitem(sys.modules, "boto3", None)   # an AWS import would now raise ImportError
    assert on_demand.main([]) == 0
    out = capsys.readouterr().out
    plan = json.loads(out.split("\nSimulation:")[0])
    assert "\nSimulation: no AWS calls were made." in out
    assert plan["registros"] == len(sys.modules["lote_construir"].cargar()) and plan["tope_usd"] == on_demand.TOPE_USD
    for name in ("lote_construir", "lote_costo"):
        assert Path(sys.modules[name].__file__) == S20 / "lote" / f"{name.removeprefix('lote_')}.py"
