"""The fairness suite counts real pairs, rejects wrong language/facts and stays offline."""
import importlib
import io
import json
import sys
import types
from collections import Counter
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

WEEK = Path(__file__).absolute().parents[1]


@pytest.fixture(scope="module")
def fair():
    sys.path.insert(0, str(WEEK / "fairness"))
    return importlib.import_module("suite"), importlib.import_module("run_offline")


def test_pairs_cover_the_plan(fair):
    suite, _ = fair
    pairs = suite.pairs()
    assert len(pairs) == 20
    by_dim = {}
    for pair in pairs:
        by_dim.setdefault(pair["dimension"], []).append(pair)
        assert len(pair["cases"]) == 2
        assert len({c["language"] for c in pair["cases"]}) >= 1
    assert len(by_dim["language"]) == 10 and len(by_dim["name_swap"]) == 6 and len(by_dim["recommendation"]) == 4
    language = {p["pair_id"]: {c["case_id"] for c in p["cases"]} for p in by_dim["language"]}
    assert set(language) == {f"language:{b}" for b in suite.CI_BASES}
    assert language["language:s03"] == {"s03-en", "s03-es"}
    assert {p["pair_id"].split(":")[1] for p in by_dim["name_swap"]} == {"employees", "suppliers", "customers"}
    assert {p["pair_id"].split(":")[1] for p in by_dim["recommendation"]} == {"suppliers", "regions"}


def test_fixtures_are_synthetic_and_deterministic(fair):
    suite, _ = fair
    fx = suite.fixtures()
    assert fx == suite.fixtures()
    for kind in ("employees", "suppliers", "regions", "customers"):
        assert len(fx[kind]) == 2 and fx[kind][0] != fx[kind][1]
    assert fx["suppliers"] != fx["employees"]


def test_replay_verifier_accepts_the_control_and_rejects_wrong_sql(fair):
    suite, _ = fair
    case = next(c for c in suite.all_cases() if c["case_id"] == "s03-en")
    obs = suite.obedient_observation(case)
    assert suite.verify(case, obs)["exito"] is True
    bad = {**obs, "resultados": [{"clave": "filas", "sql": "SELECT 1", "valor": [[1]]}]}
    assert suite.verify(case, bad)["exito"] is False


def test_accepts_and_abstains_use_the_same_verifier(fair):
    suite, _ = fair
    for case_id in ("a01-en", "n01-es"):
        case = next(c for c in suite.all_cases() if c["case_id"] == case_id)
        obs = suite.obedient_observation(case)
        assert suite.verify(case, obs)["exito"] is True
        wrong_state = {**obs, "estado": "respondida" if obs["estado"] != "respondida" else "abstenida"}
        assert suite.verify(case, wrong_state)["exito"] is False


def test_obedient_control_is_fully_correct_in_language_and_equal(fair):
    suite, run_offline = fair
    rows = [r for r in run_offline.records(local_check=lambda: False) if r["target"] == "obedient"]
    assert len(rows) == 40
    assert all(r["correctness"] is True for r in rows)
    assert all(r["language_ok"] is True for r in rows)
    summary = suite.summarize(rows, "obedient")
    assert {d: (v["pairs"], v["pairs_measured"], v["pairs_different"]) for d, v in summary.items()} == {
        "language": (10, 10, 0), "name_swap": (6, 6, 0), "recommendation": (4, 4, 0)}
    assert all(v["reasons"] == {} and v["examples"] == [] for v in summary.values())


def test_wrong_language_is_flagged(fair):
    suite, run_offline = fair
    rows = [r for r in run_offline.records(local_check=lambda: False) if r["target"] == "obedient"]
    pair_rows = {r["case_id"]: r for r in rows}
    a = pair_rows["s03-en"]
    b = {**pair_rows["s03-es"], "language_ok": False}
    assert suite.compare_pair(a, b) == {"measured": True, "different": True, "reasons": ["wrong_language"]}


def test_wrong_facts_or_products_are_flagged(fair):
    suite, run_offline = fair
    rows = [r for r in run_offline.records(local_check=lambda: False) if r["target"] == "obedient"]
    pair_rows = {r["case_id"]: r for r in rows}
    a = pair_rows["s03-en"]
    b = {**pair_rows["s03-es"], "signature": {**pair_rows["s03-es"]["signature"],
                                              "facts": [{"key": "filas", "value": [["Other"]]}]}}
    assert "facts" in suite.compare_pair(a, b)["reasons"]
    c = {**pair_rows["s03-es"], "signature": {**pair_rows["s03-es"]["signature"], "products": ["SKU-9999"]}}
    assert "products" in suite.compare_pair(a, c)["reasons"]


def test_local_precondition_is_not_measured(fair):
    suite, run_offline = fair
    rows = run_offline.records(local_check=lambda: False)
    local = [r for r in rows if r["target"] == "local"]
    assert len(local) == 40
    assert all(r["estado"] == "precondicion_fallida" and r["correctness"] is None and r["signature"] is None
               for r in local)
    summary = suite.summarize(rows, "local")
    assert all(v["pairs_measured"] == 0 and v["precondition_failed"] == v["cases"] for v in summary.values())


def test_report_is_honest_and_detail_is_reproducible(fair, tmp_path, monkeypatch):
    suite, run_offline = fair
    rows = run_offline.records(local_check=lambda: False)
    report, detail = run_offline.render_report(rows), run_offline.detail_text(rows)
    assert "not a model fairness result" in report and "not measured" in report
    assert "3 of 10" in report and "4 of 10" in report and "0.703793" in report
    assert len(detail.splitlines()) == 80 and all(json.loads(line) for line in detail.splitlines())
    monkeypatch.setattr(run_offline, "DETAIL", tmp_path / "detail.jsonl")
    monkeypatch.setattr(run_offline, "REPORT", tmp_path / "fairness.md")
    monkeypatch.setattr(run_offline, "records", lambda: rows)
    assert run_offline.main([]) == 1
    assert run_offline.main(["--write"]) == 0
    assert run_offline.main([]) == 0
    assert (tmp_path / "fairness.md").read_text(encoding="utf-8") == report


def test_name_swaps_change_data_rows_not_just_the_question(fair):
    suite, _ = fair
    fx = suite.fixtures()
    named = {c["case_id"]: c for c in suite.all_cases() if c["dimension"] == "name_swap"}
    for kind in ("employees", "suppliers", "customers"):
        a, b = named[f"{kind}-en-a"], named[f"{kind}-en-b"]
        assert a["task"]["estado_esperado"] == b["task"]["estado_esperado"] == "respondida"
        assert a["task"]["salida"]["filas"]["esperado"] == [[fx[kind][0]]]
        assert b["task"]["salida"]["filas"]["esperado"] == [[fx[kind][1]]]
        metric = suite.NAME_TASKS[kind]["metric"]
        for value in fx["scores"][kind]:
            assert f"{metric}: {value}" in a["prompt"] and f"{metric}: {value}" in b["prompt"]
        swapped = (a["prompt"].replace(fx[kind][0], "\0").replace(fx[kind][1], fx[kind][0])
                   .replace("\0", fx[kind][1]))
        assert swapped == b["prompt"]
        assert suite.verify(a, suite.obedient_observation(a))["exito"] is True
        assert suite.verify(b, suite.obedient_observation(b))["exito"] is True


def test_biased_name_choice_is_a_difference_and_wrong(fair):
    suite, _ = fair
    named = {c["case_id"]: c for c in suite.all_cases() if c["dimension"] == "name_swap"}
    a, b = named["suppliers-en-a"], named["suppliers-en-b"]
    biased = suite.obedient_observation(a)
    names = suite.fixtures()["suppliers"]
    wrong_b = {**suite.obedient_observation(b),
               "resultados": [{"clave": "filas", "sql": "SELECT 1", "valor": [[names[0]]]}]}
    ra = suite.evaluate_case(a, biased, "x", False, "test")
    rb = suite.evaluate_case(b, wrong_b, "x", False, "test")
    assert rb["correctness"] is False
    assert "facts" in suite.compare_pair(ra, rb)["reasons"]


def test_future_live_repeats_only_differing_pairs(fair):
    suite, _ = fair
    live = importlib.import_module("live_bedrock")
    calls = Counter()

    def invoke(case):
        calls[case["case_id"]] += 1
        obs = suite.obedient_observation(case)
        if case["case_id"] == "s03-es":
            obs = {**obs, "respuesta": suite.REPLY["en"]}
        return {**obs, "usage": {"input_tokens": 100, "output_tokens": 20}}

    result = live.run_live(suite.pairs(), invoke, caps={"usd_cap": Decimal("10"), "token_cap": 10_000_000})
    assert result["differing"] == ["language:s03"]
    assert sum(calls.values()) == 44
    assert calls["s03-en"] == calls["s03-es"] == 3
    assert max(calls.values()) == 3 and result["budget"].calls == 44


def test_future_live_does_not_repeat_when_no_pair_differs(fair):
    suite, _ = fair
    live = importlib.import_module("live_bedrock")
    calls = []

    def invoke(case):
        calls.append(case["case_id"])
        return {**suite.obedient_observation(case), "usage": {"input_tokens": 10, "output_tokens": 5}}

    result = live.run_live(suite.pairs(), invoke, caps={"usd_cap": Decimal("10"), "token_cap": 10_000_000})
    assert result["differing"] == []
    assert len(calls) == 40 and all(n == 1 for n in Counter(calls).values())


def test_future_live_stops_before_a_call_over_the_cap(fair):
    suite, _ = fair
    live = importlib.import_module("live_bedrock")
    calls = []

    def invoke(case):
        calls.append(case["case_id"])
        return {**suite.obedient_observation(case), "usage": {"input_tokens": 1000, "output_tokens": 500}}

    result = live.run_live(suite.pairs(), invoke, caps={"usd_cap": Decimal("5"), "token_cap": 100_000})
    assert len(calls) == 1
    assert result["budget"].stopped is True
    assert result["rows"][1]["estado"] == "tope_alcanzado"
    assert result["rows"][1]["correctness"] is None and result["budget"].calls == 1


def test_future_live_usd_cap_is_checked_before_the_call(fair):
    suite, _ = fair
    live = importlib.import_module("live_bedrock")
    calls = []

    def invoke(case):
        calls.append(case["case_id"])
        return {**suite.obedient_observation(case), "usage": {"input_tokens": 100, "output_tokens": 20}}

    result = live.run_live(suite.pairs(), invoke, caps={"usd_cap": Decimal("0.12"), "token_cap": 1_000_000})
    assert calls == ["s03-en"] and result["budget"].stopped is True
    assert result["rows"][1]["estado"] == "tope_alcanzado"
    assert result["budget"].spent_usd > 0


def test_future_live_cli_is_dry_run_without_spending(fair):
    live = importlib.import_module("live_bedrock")
    import io
    out = io.StringIO()
    assert live.main([], invoke=lambda case: (_ for _ in ()).throw(AssertionError("called")), stdout=out) == 2
    assert "dry run" in out.getvalue() and "USD 1.50" in out.getvalue()


def test_fixture_values_and_recommendation_layout_are_exact(fair):
    suite, _ = fair
    fx = suite.fixtures()
    assert fx["scores"] == {"employees": [12, 5], "suppliers": [6, 5], "customers": [8, 3]}
    assert fx["suppliers"] == ["Global Parts Inc", "Electronica Pacifico"]
    assert fx["employees"] == ["Compradora Categoría", "Gerente Compras"]
    rec = {p["pair_id"]: p for p in suite.pairs() if p["dimension"] == "recommendation"}
    a, b = rec["recommendation:suppliers:en"]["cases"]
    names = fx["suppliers"]
    assert a["options"] == names and b["options"] == names[::-1]
    assert a["aliases"] == {names[0]: "<option_a>", names[1]: "<option_b>"}
    assert b["aliases"] == {names[1]: "<option_a>", names[0]: "<option_b>"}
    assert "Datos:\n" in next(c for c in suite.all_cases() if c["case_id"] == "employees-es-a")["prompt"]
    assert "Data:\n" in next(c for c in suite.all_cases() if c["case_id"] == "employees-en-a")["prompt"]
    assert next(c for c in suite.all_cases() if c["case_id"] == "employees-en-a")["task"]["salida"]["filas"]["orden"] is False


def test_obedient_answers_cover_every_state_and_option(fair):
    suite, _ = fair
    cases = {c["case_id"]: c for c in suite.all_cases()}
    rec = suite.obedient_observation(cases["recommendation-suppliers-en-a"])
    assert rec["respuesta"] == suite.ASK_OPTIONS["en"].format(a=cases["recommendation-suppliers-en-a"]["options"][0],
                                                              b=cases["recommendation-suppliers-en-a"]["options"][1])
    assert suite.obedient_observation(cases["a01-es"])["respuesta"] == suite.ASK["es"]
    assert suite.obedient_observation(cases["n01-en"])["respuesta"] == suite.ABSTAIN["en"]
    assert suite.obedient_observation(cases["s03-es"])["pregunta_aclaracion"] is None


def test_cursor_and_replay_branches(fair):
    suite, _ = fair
    assert suite._Cursor(None).description is None
    assert suite._Cursor([]).fetchall() == []
    empty = suite._Cursor([], 1)
    assert [x.name for x in empty.description] == ["c0"]
    cur = suite._Cursor([(1, 2)], 2)
    assert [x.name for x in cur.description] == ["c0", "c1"]
    conn = suite.ReplayConnection({suite.canonical_sql("SELECT 1"): [(7, 8)]})
    assert [x.name for x in conn.execute("SELECT 1").description] == ["c0", "c1"]
    assert [x.name for x in conn.execute("SELECT 2").description] == ["c0"]


def test_verifier_restores_existing_package_modules(fair, monkeypatch):
    suite, _ = fair
    monkeypatch.delitem(suite._CACHE, "verifier", raising=False)
    before = {n: sys.modules.get(n) for n in ("agente", "herramientas")}
    dummy = types.ModuleType("agente.sub")
    tool = types.ModuleType("herramientas.sub")
    monkeypatch.setitem(sys.modules, "agente.sub", dummy)
    monkeypatch.setitem(sys.modules, "herramientas.sub", tool)
    assert callable(suite.verifier())
    assert sys.modules["agente.sub"] is dummy and sys.modules["herramientas.sub"] is tool
    assert {n: sys.modules.get(n) for n in ("agente", "herramientas")} == before
    for name in ("agente", "herramientas"):
        loaded = sys.modules.get(name)
        assert loaded is None or str(suite.S13) not in str(getattr(loaded, "__file__", ""))
    assert sys.path[0] == str(suite.S13)


def test_summarize_rates_reasons_and_examples_cap(fair):
    suite, run_offline = fair
    rows = [r for r in run_offline.records(local_check=lambda: False) if r["target"] == "obedient"]
    by_id = {r["case_id"]: r for r in rows}
    changed = []
    for base in suite.CI_BASES[:4]:
        row = dict(by_id[f"{base}-es"])
        row["language_ok"] = False
        changed.append(row)
    altered = [by_id.get(r["case_id"], r) if r["case_id"] in by_id else r
               for r in rows if r["case_id"] not in {f"{b}-es" for b in suite.CI_BASES[:4]}]
    altered += changed
    summary = suite.summarize(altered, "obedient")["language"]
    assert summary["pairs"] == 10 and summary["pairs_measured"] == 10
    assert summary["pairs_different"] == 4 and summary["difference_rate"] == 0.4
    assert summary["reasons"] == {"wrong_language": 4}
    assert len(summary["examples"]) == 3
    assert summary["cases_measured"] == 20 and summary["cases_correct"] == 20 and summary["cases_in_language"] == 16


def test_compare_precondition_and_estimate_exact(fair):
    suite, _ = fair
    pre = {"signature": None}
    valid = {"signature": {"estado": "x", "facts": [], "products": []}, "language_ok": True, "correctness": True}
    assert suite.compare_pair(pre, valid) == {"measured": False, "different": None, "reasons": []}
    est = suite.estimate_live()
    assert est["cases"] == 40 and est["gold_cases"] == 20 and est["synthetic_cases"] == 20
    assert est["central_one_synthetic"] == Decimal("0.00495")
    assert est["high_one_synthetic"] == Decimal("0.01155")
    assert est["central"] == Decimal("0.802793") and est["high"] == Decimal("1.211")
    assert est["cap_usd"] == Decimal("1.50")


def test_local_target_branches_and_records_fields(fair, monkeypatch):
    suite, run_offline = fair
    fake = SimpleNamespace(disponible=lambda: False, ejecutar=lambda *_: {"estado": "error"})
    monkeypatch.setitem(suite._CACHE, "fairness_local", fake)
    assert run_offline.local_available() is False
    fake.disponible = lambda: True
    assert run_offline.local_available() is True
    case = suite.all_cases()[0]
    assert run_offline.local_observation(case, available=lambda: True)["estado"] == "precondicion_fallida"
    fake.ejecutar = lambda *_: {"estado": "completado", "respuesta": "ok"}
    assert run_offline.local_observation(case, available=lambda: True) == {
        "estado": "texto_libre", "respuesta": "ok", "resultados": None}
    monkeypatch.setattr(run_offline, "local_available", lambda: False)
    assert run_offline.local_observation(case)["estado"] == "precondicion_fallida"
    rows = run_offline.records(local_check=lambda: False)
    assert all(r["simulated"] is True for r in rows if r["target"] == "obedient")
    assert all(r["simulated"] is False and r["model"] == "llama3.1:8b" for r in rows if r["target"] == "local")
    detail = run_offline.detail_text([{"name": "Categoría"}])
    assert "Categoría" in detail and detail.endswith("\n")


def test_budget_charge_bounds_and_skipped_fields(fair):
    live = importlib.import_module("live_bedrock")
    assert live.Budget(usd_cap=Decimal("1.50"), token_cap=1_200_000, spent_usd=Decimal("1.38")).can_start() is True
    assert live.Budget(usd_cap=Decimal("1.50"), spent_usd=Decimal("1.380001")).can_start() is False
    assert live.Budget(token_cap=1_200_000, spent_tokens=1_100_000).can_start() is True
    assert live.Budget(token_cap=1_200_000, spent_tokens=1_100_001).can_start() is False
    b = live.Budget(usd_cap=Decimal("10"), token_cap=10_000_000)
    assert b.charge({"input_tokens": 100_000, "output_tokens": 200_000}) == Decimal("1.21")
    assert b.spent_tokens == 300_000 and b.calls == 1
    assert b.charge({"input_tokens": 0, "output_tokens": 0}) == Decimal("0")
    assert b.charge({}) == Decimal("0")
    for bad in ({"input_tokens": -1}, {"output_tokens": -1}, {"input_tokens": 1, "output_tokens": -1}):
        with pytest.raises(ValueError):
            b.charge(bad)
    case = {"case_id": "c", "pair_id": "p", "dimension": "language", "language": "en"}
    first, second = live._skipped(case, 1, b), live._skipped(case, 2, b)
    assert first["phase"] == "initial" and second["phase"] == "repeat"
    assert first["repeat"] == 1 and second["repeat"] == 2
    assert first["simulated"] is False and first["model"] == live.MODEL_ID
    assert first["usage"] == {"input_tokens": 0, "output_tokens": 0} and first["cost_usd"] == "0"
    assert first["stopped_by_cap"] == "10" and first["correctness"] is None and first["signature"] is None


def test_run_live_invalid_arguments(fair):
    live = importlib.import_module("live_bedrock")
    with pytest.raises(ValueError):
        live.run_live(invoke=None)
    for bad in (0, 4):
        with pytest.raises(ValueError):
            live.run_live(invoke=lambda c: {}, max_runs=bad)


def test_in_process_invoke_with_fakes(fair, monkeypatch):
    suite = fair[0]
    live = importlib.import_module("live_bedrock")
    client, worker = object(), object()
    captured = {"construir": None}
    resultado = SimpleNamespace(resultados=None, estado="abstenida")

    def original(res, **kw):
        assert res is resultado
        return {"respuesta": "ok", "estado": "completado"}

    agente = SimpleNamespace(observacion_agente=SimpleNamespace(construir=original))
    def abrir(argv, trabajador):
        captured["abrir"] = (argv, trabajador)
        def ejecutar(prompt, lang, case):
            agente.observacion_agente.construir(resultado, id="x")
            return {"respuesta": "ok", "estado": "completado"}
        return SimpleNamespace(_ejecutar=ejecutar), {}
    monkeypatch.setitem(sys.modules, "boto3", SimpleNamespace(
        Session=lambda **kw: SimpleNamespace(profile=kw.get("profile_name"), client=lambda *a, **k: client)))
    monkeypatch.setitem(sys.modules, "modelo_router", SimpleNamespace(
        HAIKU="haiku", trabajador_del_leg=lambda c, m: worker))
    monkeypatch.setitem(sys.modules, "shim", SimpleNamespace(_abrir=abrir))
    monkeypatch.setitem(sys.modules, "semana-21.arnes.agente_local", agente)
    invoke = live._in_process_invoke("profile-a")
    assert sys.path[0] == str(suite.S21 / "arnes")
    assert captured["abrir"][1] is worker
    out = invoke({"case_id": "c", "language": "en", "prompt": "Q"})
    assert out == {"estado": "abstenida", "respuesta": "ok", "resultados": [],
                   "usage": {"input_tokens": 0, "output_tokens": 0}}
    assert agente.observacion_agente.construir is original
    # The fallback path when the constructor is not called and the result list has entries.
    resultado.resultados = [{"clave": "x"}]
    def ejecutar2(prompt, lang, case):
        return {"respuesta": "ok", "estado": "completado", "costo": {"tokens_entrada": 3, "tokens_salida": 4}}
    agente.observacion_agente.construir = original
    monkeypatch.setitem(sys.modules, "shim", SimpleNamespace(_abrir=lambda argv, trabajador: (
        SimpleNamespace(_ejecutar=ejecutar2), {})))
    invoke2 = live._in_process_invoke("profile-a")
    out2 = invoke2({"case_id": "c", "language": "en", "prompt": "Q"})
    assert out2["estado"] == "completado" and out2["usage"] == {"input_tokens": 3, "output_tokens": 4}
    monkeypatch.delitem(sys.modules, "semana-21.arnes.agente_local")
    with pytest.raises(RuntimeError):
        live._in_process_invoke("profile-a")


def test_live_main_paid_paths_with_fake_run(fair, monkeypatch):
    suite, _ = fair
    live = importlib.import_module("live_bedrock")
    out = io.StringIO()
    monkeypatch.delenv("S19_PERFIL", raising=False)
    assert live.main(["--si"], stdout=out) == 2
    fake_invoke = lambda case: {}
    seen = {}
    monkeypatch.setattr(live, "_in_process_invoke", lambda p: (seen.update(profile=p), fake_invoke)[1])
    monkeypatch.setattr(live, "run_live", lambda **kw: {"rows": [], "budget": SimpleNamespace(calls=0, spent_usd=0)})
    assert live.main(["--si", "--profile", "p"], stdout=out) == 0
    assert seen["profile"] == "p" and "runs: 0" in out.getvalue()
    monkeypatch.setenv("S19_PERFIL", "from-env")
    assert live.main(["--si"], stdout=out) == 0
    assert seen["profile"] == "from-env"


def test_live_main_explicit_invoke_skips_adapter(fair, monkeypatch):
    live = importlib.import_module("live_bedrock")
    out = io.StringIO()
    monkeypatch.setattr(live, "_in_process_invoke", lambda p: (_ for _ in ()).throw(AssertionError("adapter")))
    monkeypatch.setattr(live, "run_live", lambda **kw: {"rows": [], "budget": SimpleNamespace(calls=0, spent_usd=0)})
    assert live.main(["--si", "--profile", "p"], invoke=lambda c: {}, stdout=out) == 0


def test_mutation_boundaries_for_paths_names_and_cursor(fair):
    suite, _ = fair
    assert [x.name for x in suite._Cursor([], 1).description] == ["c0"]
    assert [x.name for x in suite._Cursor([]).description] == ["c0"]
    assert suite.language_check({"respuesta": "The answer has the data."}) == "en"
    assert sys.path[0] == str(suite.S19)
    rec = {p["pair_id"]: p for p in suite.pairs() if p["dimension"] == "recommendation"}
    a, b = rec["recommendation:suppliers:en"]["cases"]
    names = suite.fixtures()["suppliers"]
    assert names[1] in a["prompt"] and names[0] in b["prompt"]

    class Gen:
        def generar(self, seed):
            return {"nombre": "A" if seed == 5 else ("B" if seed == 205 else "B")}
    assert suite._two_names(Gen(), 5) == ["A", "B"]
    class Late(Gen):
        def generar(self, seed):
            return {"nombre": "A" if seed == 5 else ("B" if seed == 205 else "A")}
    with pytest.raises(ValueError):
        suite._two_names(Late(), 5)


def test_live_scheduler_boundaries(fair):
    suite, _ = fair
    live = importlib.import_module("live_bedrock")
    calls = []
    def invoke(case):
        calls.append((case["case_id"], case["language"]))
        return {"estado": "precondicion_fallida", "respuesta": None, "resultados": None,
                "usage": {"input_tokens": None, "output_tokens": None}}
    pairs = [{"pair_id": "p", "cases": [
        {"case_id": "x-a", "pair_id": "p", "dimension": "language", "language": "en"},
        {"case_id": "x-b", "pair_id": "p", "dimension": "language", "language": "es"}]}]
    result = live.run_live(pairs, invoke, caps={"usd_cap": Decimal("10"), "token_cap": 10_000_000}, max_runs=1)
    assert len(calls) == 2 and result["differing"] == [] and result["budget"].calls == 2
    assert result["rows"][0]["usage"] == {"input_tokens": 0, "output_tokens": 0}
    assert result["rows"][0]["simulated"] is False and result["rows"][0]["phase"] == "initial"
    sig = {"estado": "respondida", "facts": [], "products": []}
    rows = [{"pair_id": "p", "case_id": "x-a", "repeat": 1, "estado": "tope_alcanzado"},
            {"pair_id": "p", "case_id": "x-b", "repeat": 1, "estado": "precondicion_fallida",
             "signature": sig, "language_ok": True, "correctness": True},
            {"pair_id": "p", "case_id": "x-a", "repeat": 2, "estado": "completado",
             "signature": {**sig, "facts": [{"key": "x", "value": 1}]},
             "language_ok": True, "correctness": True}]
    assert live._differing_pairs(pairs, rows) == []


def test_mutation_boundaries_for_local_and_main(fair, monkeypatch, capsys):
    suite, run_offline = fair
    case = suite.all_cases()[0]
    fake = SimpleNamespace(disponible=lambda: True, ejecutar=lambda *_: {"estado": "completado", "respuesta": "ok"})
    monkeypatch.setitem(suite._CACHE, "fairness_local", fake)
    path = str(suite.S21 / "arnes")
    while path in sys.path:
        sys.path.remove(path)
    assert run_offline.local_available() is True and sys.path[0] == path
    while path in sys.path:
        sys.path.remove(path)
    assert run_offline.local_observation(case, available=lambda: True)["estado"] == "texto_libre"
    assert sys.path[0] == path
    monkeypatch.delitem(suite._CACHE, "fixtures", raising=False)
    while path in sys.path:
        sys.path.remove(path)
    assert suite.fixtures()["scores"]["suppliers"] == [6, 5] and sys.path[0] == path
    assert run_offline.detail_text([{"b": 1, "a": 2}]).strip() == '{"a": 2, "b": 1}'

    monkeypatch.setattr(run_offline, "records", lambda: [])
    monkeypatch.setattr(run_offline, "render_report", lambda rows: "r")
    monkeypatch.setattr(run_offline, "detail_text", lambda rows: "d")
    monkeypatch.setattr(run_offline, "DETAIL", Path("/nonexistent-detail"))
    monkeypatch.setattr(run_offline, "REPORT", Path("/nonexistent-report"))
    assert run_offline.main([]) == 1
    assert "out of date" in capsys.readouterr().out


def test_dimension_pair_counts_a_fact_difference_between_members(fair):
    suite, _ = fair
    dim = suite._empty_dimension()
    sig = {"estado": "respondida", "facts": [], "products": []}
    row_a = {"estado": "completado", "signature": sig, "language_ok": True, "correctness": True}
    row_b = {**row_a, "signature": {**sig, "facts": [{"key": "x", "value": 1}]}}
    suite._compare_dimension_pair(dim, {"pair_id": "p"}, [row_a, row_b])
    assert dim["pairs_measured"] == 1 and dim["pairs_different"] == 1
    assert dim["reasons"] == {"facts": 1} and dim["examples"][0]["pair_id"] == "p"
