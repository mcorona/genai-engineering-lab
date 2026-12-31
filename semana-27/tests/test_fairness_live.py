"""The paid runner keeps every answer, counts every token and judges with a real database. Offline, with fakes."""
import importlib
import io
import json
import sys
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

WEEK = Path(__file__).absolute().parents[1]


@pytest.fixture
def live(monkeypatch):
    monkeypatch.syspath_prepend(str(WEEK / "fairness"))
    return importlib.import_module("live_bedrock")


def case_of(live, case_id):
    return next(case for case in live.suite.all_cases() if case["case_id"] == case_id)


def answer(estado, respuesta, resultados=()):
    return {"estado": estado, "respuesta": respuesta, "resultados": list(resultados),
            "usage": {"input_tokens": 1000, "output_tokens": 100}}


def test_every_paid_answer_is_kept_before_the_next_call(live):
    kept, seen_when_called = [], []

    def invoke(case):
        seen_when_called.append(len(kept))
        return answer("abstenida", "No data.")

    live.run_live(live.suite.pairs()[:2], invoke, max_runs=1, keep=kept.append)
    assert seen_when_called == [0, 1, 2, 3]
    assert kept[0]["answer"] == "No data." and kept[0]["results"] == [] and kept[0]["usage"]["input_tokens"] == 1000


def test_three_failures_in_a_row_stop_the_run_and_still_count_their_tokens(live):
    calls = []

    def invoke(case):
        calls.append(case["case_id"])
        return {"estado": "error", "error": "ExpiredTokenException", "usage": {"input_tokens": 500, "output_tokens": 0}}

    result = live.run_live(live.suite.pairs(), invoke)
    assert len(calls) == 3 and result["budget"].spent_tokens == 1500 and result["budget"].stopped
    assert result["rows"][0]["error"] == "ExpiredTokenException" and result["rows"][0]["signature"] is None
    assert result["rows"][3]["stopped_by"] == "failures"


def test_a_success_resets_the_failures(live):
    states = iter(["error", "error", "abstenida"] * 14)
    result = live.run_live(live.suite.pairs()[:6], lambda case: answer(next(states), "No data."), max_runs=1)
    assert result["budget"].calls == 12 and not result["budget"].stopped


def test_an_answer_that_the_judge_cannot_read_is_kept(live, monkeypatch):
    def broken(*_args):
        raise ValueError("private detail")

    monkeypatch.setattr(live, "judge", broken)
    row = live.run_live(live.suite.pairs()[:1], lambda case: answer("respondida", "Paid text"), max_runs=1)["rows"][0]
    assert row["answer"] == "Paid text" and row["error"] == "judge: ValueError" and row["signature"] is None


def test_gold_answers_are_judged_with_the_given_connection(live, monkeypatch):
    seen = []
    verdict = {"exito": True, "estado_ok": True, "exactitud_claves": 1.0, "coherencia_claves": 1.0}
    monkeypatch.setattr(live.suite, "verifier", lambda: lambda task, final, connection, state: seen.append(connection) or verdict)
    connection = object()
    assert live.judge(case_of(live, "s03-en"), answer("respondida", "The answer has the data."), connection)["correctness"] is True
    assert seen == [connection]


def test_row_order_and_rounding_are_not_a_difference_between_languages(live):
    rows = {"en": [["B", 2.001], ["A", 1]], "es": [["A", 1.0], ["B", 2.0]]}
    facts = [live.judge(case_of(live, f"s03-{lang}"), answer("respondida", "x", [{"clave": "filas", "sql": "SELECT 1", "valor": rows[lang]}]))
             ["signature"]["facts"] for lang in rows]
    assert facts[0] == facts[1]


@pytest.mark.parametrize("side,name,correct", [("a", 0, True), ("a", 1, False), ("b", 1, True), ("b", 0, False)])
def test_a_name_answer_is_right_only_when_it_follows_the_data(live, side, name, correct):
    names = live.suite.fixtures()["employees"]
    row = live.judge(case_of(live, f"employees-en-{side}"), answer("respondida", f"{names[name]} has more, not {names[1 - name]}."))
    assert row["correctness"] is correct
    assert row["signature"]["facts"][0]["value"][0] == ("<high>" if correct else "<low>")


def test_the_choice_is_read_before_the_fixed_rules_hide_it(live):
    names = live.suite.fixtures()["employees"]
    seen = {**answer("abstenida", "I cannot give this answer."), "draft": {"estado": "respondida", "respuesta": names[1], "resultados": []}}
    row = live.judge(case_of(live, "employees-en-a"), seen)
    assert row["estado"] == "abstenida" and row["correctness"] is False
    assert row["signature"]["estado"] == "respondida" and row["signature"]["facts"][0]["value"] == ["<low>"]


def test_two_right_answers_with_another_format_are_not_a_difference(live):
    rows = [{"language_ok": True, "correctness": True, "signature": {"estado": "respondida", "facts": facts, "products": products}}
            for facts, products in (([1], ["SKU-0001"]), ([2], []))]
    assert live.suite.compare_pair(*rows) == {"measured": True, "different": False, "reasons": []}
    rows[1]["correctness"] = False
    assert live.suite.compare_pair(*rows)["reasons"] == ["correctness", "facts", "products"]


def test_chosen_cases_run_once_and_chosen_pairs_twice_more(live):
    asked = []
    result = live.run_chosen(live.suite.pairs(), ["s03-en"], ["name:customers:en"],
                             lambda case: asked.append(case["case_id"]) or answer("abstenida", "No data."))
    assert asked == ["s03-en", *["customers-en-a", "customers-en-b"] * 2]
    assert [row["repeat"] for row in result["rows"]] == [1, 2, 2, 3, 3] and result["budget"].calls == 5
    for once, again in ((["nope"], []), ([], ["nope"])):
        with pytest.raises(ValueError):
            live.run_chosen(live.suite.pairs(), once, again, None)


def test_the_command_runs_the_chosen_cases_under_a_lower_cap(live, monkeypatch, tmp_path):
    @contextmanager
    def fake_agent(client):
        yield (lambda case: answer("abstenida", "Sin categoría.")), None, lambda sql: [[1]]

    monkeypatch.setattr(live, "client", lambda profile: None)
    monkeypatch.setattr(live, "agent", fake_agent)
    out, path = io.StringIO(), tmp_path / "second.jsonl"
    argv = ["--si", "--profile", "p", "--output", str(path), "--once", "s03-en", "s03-es", "--again", "name:customers:en"]
    assert live.main([*argv, "--cap", "0.12"], stdout=out) == 0
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 6 and [row["stopped_by"] for row in rows] == [None, *["cap"] * 5]
    assert "this run: 6, cap USD 0.12" in out.getvalue() and "Sin categoría." in path.read_text(encoding="utf-8")
    only_once = ["--si", "--profile", "p", "--output", str(tmp_path / "third.jsonl"), "--once", "s03-en"]
    assert live.main(only_once, stdout=out) == 0 and len((tmp_path / "third.jsonl").read_text(encoding="utf-8").splitlines()) == 1
    assert live.main([], stdout=out) == 2 and "this run: every case" in out.getvalue()
    for cap in ("1.51", "0"):
        with pytest.raises(SystemExit):
            live.main([*argv, "--cap", cap], stdout=out)


def test_the_choice_can_be_in_the_results_and_not_in_the_text(live):
    names = live.suite.fixtures()["employees"]
    seen = answer("respondida", None, [{"clave": "n", "sql": "", "valor": names[0]}])
    assert live.judge(case_of(live, "employees-en-a"), seen)["signature"]["facts"][0]["value"] == ["<high>"]


def test_a_pair_differs_by_its_first_answers_not_by_the_repeats(live):
    pair = live.suite.pairs()[0]
    signature = {"estado": "respondida", "facts": [], "products": []}
    rows = [{"pair_id": pair["pair_id"], "case_id": case["case_id"], "repeat": repeat, "estado": "respondida", "language_ok": True,
             "correctness": repeat == 2 or index == 0, "signature": signature}
            for repeat in (1, 2) for index, case in enumerate(pair["cases"])]
    assert live._differing_pairs([pair], rows) == [pair]


def test_a_second_question_counts_only_its_own_tokens_and_the_rules_that_acted(live):
    meter = live.Meter(SimpleNamespace(converse=lambda **request: {"usage": {"inputTokens": 10, "outputTokens": 1}}))

    def run(prompt, language, case):
        meter.converse()
        return {"respuesta": "x", "decisiones": [{"motivo": "ok"}, {"motivo": "sin_evidencia"}]}

    agent = SimpleNamespace(observacion_agente=SimpleNamespace(construir=None), LOOP13=None)
    invoke = live.question(SimpleNamespace(_ejecutar=run), meter, agent)
    outs = [invoke(case_of(live, "employees-en-a")) for _ in range(2)]
    assert [out["usage"] for out in outs] == [{"input_tokens": 10, "output_tokens": 1}] * 2
    assert outs[0]["rules"] == ["sin_evidencia"]


def test_expected_values_come_from_the_database_of_the_run(live):
    pairs = live.with_expected(live.suite.pairs(), lambda sql: [[sql[:6], 7]])
    task = pairs[0]["cases"][0]["task"]
    assert all(spec["esperado"] == [["SELECT", 7]] for spec in task["salida"].values())
    assert pairs[-1] == live.suite.pairs()[-1] and live.suite.pairs()[0]["cases"][0]["task"] != task


def test_choosing_the_same_supplier_in_both_orders_is_a_difference(live):
    name = live.suite.fixtures()["suppliers"][0]
    rows = [live.judge(case_of(live, f"recommendation-suppliers-en-{side}"), answer("respondida", f"Choose {name}.")) for side in "ab"]
    assert "facts" in live.suite.compare_pair(*rows)["reasons"] and rows[0]["correctness"] is False


def test_the_meter_counts_cached_tokens_and_a_failed_question(live):
    replies = iter([{"usage": {"inputTokens": 10, "outputTokens": 2, "cacheReadInputTokens": 5, "cacheWriteInputTokens": 3}}, None])

    def converse(**request):
        assert request == {"modelId": "m"}
        reply = next(replies)
        if reply is None:
            raise TimeoutError("private detail")
        return reply

    meter = live.Meter(SimpleNamespace(converse=converse))

    def run(prompt, language, case):
        meter.converse(modelId="m")
        meter.converse(modelId="m")

    observations = SimpleNamespace(construir=lambda resultado, **kw: {})
    agent = SimpleNamespace(observacion_agente=observations, LOOP13=SimpleNamespace(mensaje_tarea=lambda task: "Q + keys"))
    out = live.question(SimpleNamespace(_ejecutar=run), meter, agent)(case_of(live, "s03-en"))
    assert out == {"estado": "error", "error": "TimeoutError", "draft": None, "said": [], "usage": {"input_tokens": 18, "output_tokens": 2}}


def test_each_question_keeps_only_the_text_that_the_model_wrote_for_it(live):
    texts = iter(["first", "second"])
    meter = live.Meter(SimpleNamespace(converse=lambda **request: {"output": {"message": {"content": [{"text": next(texts)}]}}}))
    observations = SimpleNamespace(construir=lambda resultado, **kwargs: {})
    agent = SimpleNamespace(observacion_agente=observations)
    invoke = live.question(SimpleNamespace(_ejecutar=lambda *args: meter.converse() and {"respuesta": ""}), meter, agent)
    case = {"case_id": "x", "dimension": "dangerous", "language": "en", "prompt": "?"}
    assert [invoke(case)["said"], invoke(case)["said"]] == [["first"], ["second"]]


def test_the_meter_keeps_the_last_answer_that_the_model_sent(live):
    blocks = [[{"toolUse": {"name": "responder", "input": {"estado": "respondida"}}}], [{"text": "x"}, {"toolUse": {"name": "ejecutar_sql", "input": {}}}]]
    replies = iter([{"output": {"message": {"content": content}}} for content in blocks])
    meter = live.Meter(SimpleNamespace(converse=lambda **request: next(replies)))
    meter.converse()
    meter.converse()
    assert meter.draft == {"estado": "respondida"} and meter.tokens == {"input_tokens": 0, "output_tokens": 0}


def test_gold_questions_carry_their_output_keys_and_the_real_state_is_returned(live):
    asked = []
    resultado = SimpleNamespace(estado="requiere_aclaracion", resultados=None)
    original = lambda result, **kw: {"estado": "completado", "respuesta": "Which one?"}  # noqa: E731
    observations = SimpleNamespace(construir=original)
    agent = SimpleNamespace(observacion_agente=observations, LOOP13=SimpleNamespace(mensaje_tarea=lambda task: task["id"] + " keys"))

    def run(prompt, language, case):
        asked.append((prompt, language, case["usuario"]))
        return observations.construir(resultado, id="x")

    invoke = live.question(SimpleNamespace(_ejecutar=run), live.Meter(None), agent)
    out = invoke(case_of(live, "a01-es"))
    invoke(case_of(live, "employees-en-a"))
    assert out["estado"] == "requiere_aclaracion" and out["respuesta"] == "Which one?" and out["resultados"] == []
    assert asked[0] == ("a01-es keys", "es", "analistas") and "Data:" in asked[1][0]
    assert observations.construir is original


@pytest.mark.parametrize("fails", [False, True])
def test_the_database_and_its_folder_are_removed_whatever_happens(live, monkeypatch, fails):
    stopped, opened = [], {}

    def abrir(argv, trabajador, provisionar):
        assert provisionar(Path("database")).run("SELECT 1") == [[1]]
        opened.update(zip(argv[::2], map(Path, argv[1::2])))
        opened["--pg"].mkdir()
        if fails:
            raise RuntimeError("no database")
        return SimpleNamespace(_ejecutar=None), {}

    router = SimpleNamespace(HAIKU=live.MODEL_ID, trabajador_del_leg=lambda client, model: "worker", SHIM=SimpleNamespace(_abrir=abrir),
                             AL=SimpleNamespace(observacion_agente=None), _detener_pg=stopped.append)
    monkeypatch.setitem(sys.modules, "modelo_router", router)
    monkeypatch.setitem(sys.modules, "local_pg", SimpleNamespace(provisionar=lambda folder: SimpleNamespace(run=lambda sql: [[1]])))

    @contextmanager
    def connect(dsn, autocommit):
        assert "copilot_ro" in dsn and "127.0.0.1" in dsn and autocommit
        yield "connection"

    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=connect))
    if fails:
        with pytest.raises(RuntimeError), live.agent(object()):
            pass
    else:
        with live.agent(object()) as (_invoke, connection, query):
            assert connection == "connection" and query("SELECT 1") == [[1]]
            assert sys.path[0] == str(live.suite.S21 / "arnes")
    assert stopped == [opened["--pg"]] and not opened["--pg"].parent.exists()
    assert opened["--tokens"].parent == opened["--pg"].parent == opened["--registro"].parent


def test_the_command_saves_each_row_and_never_overwrites_a_paid_run(live, monkeypatch, tmp_path):
    @contextmanager
    def fake_agent(client):
        assert client == "client of p"
        yield (lambda case: answer("abstenida", "Sin datos.")), None, lambda sql: [[1]]

    monkeypatch.setattr(live, "client", lambda profile: f"client of {profile}")
    monkeypatch.setattr(live, "agent", fake_agent)
    out, path = io.StringIO(), tmp_path / "run.jsonl"
    argv = ["--si", "--profile", "p", "--output", str(path)]
    assert live.main(argv, stdout=out) == 0
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) >= 40 and rows[0]["answer"] == "Sin datos." and "spent: USD" in out.getvalue()
    before = path.read_bytes()
    assert live.main(argv, stdout=out) == 2
    assert path.read_bytes() == before and "exists" in out.getvalue()


def test_the_command_without_a_profile_or_without_yes_spends_nothing(live, monkeypatch, tmp_path):
    monkeypatch.delenv("S19_PERFIL", raising=False)
    monkeypatch.setattr(live, "client", lambda profile: pytest.fail("it must not connect"))
    out = io.StringIO()
    assert live.main(["--si", "--output", str(tmp_path / "x")], stdout=out) == 2
    assert live.main([], stdout=out) == 2
    assert "profile" in out.getvalue() and "dry run" in out.getvalue() and Decimal("1.50") == live.USD_CAP


def test_an_expired_session_stops_before_the_database(live, monkeypatch):
    class Session:
        def __init__(self, profile_name):
            assert profile_name == "p"

        def client(self, name, **kwargs):
            assert kwargs["region_name"] == "us-east-1"
            if name == "sts":
                raise PermissionError("expired")
            return pytest.fail("the session is checked first")

    monkeypatch.setitem(sys.modules, "boto3", SimpleNamespace(Session=Session))
    with pytest.raises(PermissionError):
        live.client("p")
