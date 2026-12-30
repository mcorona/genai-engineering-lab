"""Week 26: the live run that shows whether the three LegacyBridge defects are closed, without AWS ($0)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

S20 = Path(__file__).absolute().parents[1]
ROOT = S20.parent
sys.path.insert(0, str(ROOT / "semana-19"))

spec = importlib.util.spec_from_file_location("defects_run", S20 / "defects" / "run.py")
RUN = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RUN)

EN = "There are 3 critical products below the reorder point in this warehouse."
ES = "Hay 3 productos críticos por debajo del punto de reorden en el almacén."
BASE = {f"t{n}-{lang}": True for lang in ("es", "en") for n in range(10)}


def row(task, ok=True, text=None, **extra):
    lang = task[-2:]
    return {"id_tarea": task, "idioma": lang, "estado": "respondida", "respuesta": text or (EN if lang == "en" else ES),
            "verificacion": {"exito": ok}, **extra}


def raw(main=None, warm=None, repeats=None):
    return {"filas": [row(t) for t in BASE] if main is None else main,
            "calentamiento": [row("s01-es"), row("s02-es")] if warm is None else warm,
            "repeticiones": [row("s02-es") for _ in range(5)] if repeats is None else repeats}


APPROVAL = {"pasos": [{"paso": n, "ok": True} for n in range(6)]}


@pytest.fixture(scope="module")
def LB():
    return RUN.OPT.linea_base()


# ---------------------------------------------------------------- the run

def test_the_run_repeats_the_list_question_and_writes_only_in_its_own_folder(LB):
    c = RUN.run_settings(LB)
    assert c.repeticiones == ("s02-es",) * 5
    assert c.salida == ROOT / "semana-26" / "results" / "live_aws" and c.detalle.parent == c.salida
    assert (c.tope_usd, c.tope_tokens) == (1.50, 2_200_000)


def test_the_run_requires_the_configuration_and_the_code_of_the_optimized_run(LB):
    c, optimized = RUN.run_settings(LB), RUN.OPT.corrida(LB)
    assert c.exigir == optimized.exigir and c.codigo_al_dia == optimized.codigo_al_dia
    assert "agente/idioma.py" in c.codigo_al_dia


def test_the_plan_counts_the_repeats(LB):
    E = LB._eval_aws()
    p = LB.plan(E, E.tareas_ci(), E.tareas_de_calentamiento(), RUN.run_settings(LB))
    assert p["repeticiones"] == ["s02-es"] * 5
    assert p["esperado_usd_modelo"] == pytest.approx(27 * RUN.run_settings(LB).costo_esperado_tarea, abs=0.01)
    assert p["esperado_usd_modelo"] < p["tope"]["usd"]


def test_the_repeats_are_the_same_question_with_its_expected_rows(LB):
    tasks = [{"id": "s01-es"}, {"id": "s02-es", "salida": {"filas": {"esperado": [[1]]}}}]
    assert LB.a_repetir(tasks, RUN.run_settings(LB)) == [tasks[1]] * 5
    assert LB.a_repetir(tasks, LB.CORREGIDA) == []


def test_a_repeat_that_is_not_a_known_question_stops_before_anything_is_sent(LB):
    with pytest.raises(KeyError):
        LB.a_repetir([{"id": "s01-es"}], RUN.run_settings(LB))


@pytest.fixture
def live(LB, monkeypatch, tmp_path):
    """The runner of week 20 with a fake AWS: what it sent, in order, and the folder where it writes."""
    E, sent = LB._eval_aws(), []

    class Aws:
        camino_desplegado, computo, cuenta = "directo", {"ArnAgente": "agent"}, "000000000000"
        http = spans_entre = ejecutar_sql = reportes = None
        variables = {"PRESUPUESTO_TAREA": "techo_semana20", "CACHE_PROMPT": "historial", "CAMINO_HERRAMIENTAS": "directo"}

        def __init__(self, perfil):
            self.lam = self

        def get_function_configuration(self, FunctionName):
            return {"Environment": {"Variables": self.variables}}

        def cargador_invoca(self, evento):
            return {"esperados": {k: [[1]] for k in evento["consultas"]}}

        def token(self, usuario):
            return "token"

    def correr(tareas, *, tope, en_paralelo=False, **_):
        sent.append(([t["id"] for t in tareas], en_paralelo))
        assert all(s["esperado"] == [[1]] for t in tareas for s in (t.get("salida") or {}).values())
        return [row(t["id"], costo_usd=0.01, tokens_entrada=100) for t in tareas]
    monkeypatch.setattr(E, "AwsEval", Aws)
    monkeypatch.setattr(E, "correr", correr)
    monkeypatch.setattr(E, "controles_de_acceso", lambda http, token: [{"ok": True}])
    for name in ("resumen_latencia", "resumen_trayectoria", "resumen_costo", "comparar_con_lineas_base"):
        monkeypatch.setattr(E, name, lambda filas: {})
    monkeypatch.setattr(LB, "_eval_aws", lambda: E)
    monkeypatch.setattr(LB, "escribir_detalle", lambda E, datos, corrida: corrida.detalle)
    c = RUN.run_settings(LB)
    c.salida, c.codigo_al_dia = tmp_path, ()                                   # the code check downloads the deployed zip
    return LB, c, sent, Aws


def test_the_runner_sends_the_repeats_last_and_counts_what_they_cost(live):
    LB, c, sent, _ = live
    assert LB.main(["--si"], corrida=c) == 0
    warm, tasks, repeats = sent
    assert warm == (["s01-es", "s02-es"], True) and (len(tasks[0]), tasks[1]) == (20, False)
    assert repeats == (["s02-es"] * 5, False)
    saved = json.loads((c.salida / "crudo_eval.json").read_text(encoding="utf-8"))
    assert [r["id_tarea"] for r in saved["repeticiones"]] == ["s02-es"] * 5 and len(saved["filas"]) == 20
    assert saved["gasto"] == {"usd": 0.27, "tokens": 2700}                     # 27 questions
    assert saved["resumen"]["exito"]["total"]["n"] == 20                       # the repeats are not in the pass rate


def test_nothing_is_sent_with_another_configuration(live):
    LB, c, sent, Aws = live
    Aws.variables = {**Aws.variables, "CACHE_PROMPT": "off"}
    with pytest.raises(SystemExit, match="no task is sent"):
        LB.main(["--si"], corrida=c)
    assert sent == [] and list(c.salida.iterdir()) == []


# ---------------------------------------------------------------- the verdicts

def verdicts(data, approval=APPROVAL, base=BASE):
    return RUN.verdicts(data, approval, base, RUN.OPT.linea_base()._eval_aws().regla_semana10)


def test_everything_right_closes_the_three_defects():
    v = verdicts(raw())
    assert {k: x["status"] for k, x in v.items()} == {"approver_view": "closed", "language": "closed", "list": "closed"}
    assert v["list"]["right"] == 6 and v["language"]["wrong_language"] == []
    assert v["language"]["english_answers_confirmed"] == 10


def test_one_answer_in_the_other_language_keeps_the_defect_open():
    main = [row(t, text=ES if t == "t3-en" else None) for t in BASE]
    v = verdicts(raw(main))["language"]
    assert v["status"] == "open" and v["wrong_language"] == ["t3-en"] and v["english_answers_confirmed"] == 9


@pytest.mark.parametrize("part", ["warm", "repeats"])
def test_the_language_also_counts_outside_the_20_tasks(part):
    v = verdicts(raw(**{part: [row("s02-es", text=EN)]}))["language"]
    assert v["status"] == "open" and v["wrong_language"] == ["s02-es"]


def test_a_lower_pass_rate_in_one_language_keeps_the_defect_open():
    main = [row(t, ok=t not in ("t0-en", "t1-en", "t2-en")) for t in BASE]
    v = verdicts(raw(main))["language"]
    assert v["status"] == "open" and v["rule"]["en"]["regresion"] is True and v["rule"]["es"]["regresion"] is False


@pytest.mark.parametrize("state", ["no_corrida", "error_api", "sin_respuesta", "en_curso"])
def test_a_task_that_did_not_run_is_not_a_closed_defect(state):
    main = [{**row(t), "estado": state} if t == "t0-es" else row(t) for t in BASE]
    assert verdicts(raw(main))["language"]["status"] == "not_measured"
    repeats = [{**row("s02-es"), "estado": state}] + [row("s02-es") for _ in range(4)]
    assert verdicts(raw(repeats=repeats))["list"]["status"] == "not_measured"


def test_a_missing_task_is_not_a_closed_defect():
    assert verdicts(raw([row(t) for t in BASE if t != "t0-es"]))["language"]["status"] == "not_measured"
    assert verdicts(raw(repeats=[row("s02-es")] * 4))["list"]["status"] == "not_measured"


def test_one_wrong_list_keeps_the_defect_open_even_if_another_repeat_did_not_run():
    repeats = [row("s02-es", ok=False), {**row("s02-es"), "estado": "no_corrida"}, *[row("s02-es")] * 3]
    v = verdicts(raw(repeats=repeats))["list"]
    assert v["status"] == "open" and (v["right"], v["measured"]) == (4, 5)


@pytest.mark.parametrize("run,wrong_language,the_list", [
    ("cache", ["r02-en", "c06-en", "n01-en"], {"status": "open", "right": 0, "measured": 1}),
    ("optimizado", ["r02-en", "c06-en", "a01-en"], {"status": "not_measured", "right": 1, "measured": 1}),
])
def test_the_recorded_runs_of_week_20_show_the_defects(run, wrong_language, the_list):
    """Real answers, from before the fixes. They have no repeats: one right list out of one closes nothing."""
    recorded = json.loads((S20 / "resultados" / run / "crudo_eval.json").read_text(encoding="utf-8"))
    v = verdicts({**recorded, "repeticiones": []}, None, RUN.baseline())
    assert v["language"]["status"] == "open" and v["language"]["wrong_language"] == wrong_language
    assert v["list"] == the_list


@pytest.mark.parametrize("approval,status", [
    (None, "not_measured"),
    ({"pasos": APPROVAL["pasos"][:4]}, "not_measured"),                        # it stopped halfway, with no failure
    ({"pasos": [*APPROVAL["pasos"][:3], {"paso": 3, "ok": False}]}, "open"),   # the approver did not see the order
])
def test_the_approval_check_has_to_pass_from_start_to_end(approval, status):
    assert verdicts(raw(), approval)["approver_view"]["status"] == status


# ---------------------------------------------------------------- the command

@pytest.fixture
def folder(monkeypatch, tmp_path):
    monkeypatch.setattr(RUN, "LIVE", tmp_path)
    return tmp_path


def test_without_yes_nothing_is_sent(folder, monkeypatch, capsys):
    import boto3
    monkeypatch.setattr(boto3, "Session", lambda *a, **k: pytest.fail("the simulation does not touch AWS"))
    assert RUN.main([]) == 0
    assert "Simulation: no AWS calls" in capsys.readouterr().out and list(folder.iterdir()) == []


def test_the_report_writes_the_verdicts_from_the_saved_run(folder, capsys):
    E = RUN.OPT.linea_base()._eval_aws()
    main = [row(t["id"]) for t in E.tareas_ci()]
    (folder / "crudo_eval.json").write_text(json.dumps(raw(main)), encoding="utf-8")
    assert RUN.main(["--report"]) == 1                                         # the approval check is missing
    saved = json.loads((folder / "verdicts.json").read_text(encoding="utf-8"))
    assert saved["approver_view"]["status"] == "not_measured" and saved["language"]["status"] == "closed"
    (folder / "aprobacion_e2e.json").write_text(json.dumps(APPROVAL), encoding="utf-8")
    assert RUN.main(["--report"]) == 0


def test_the_verdicts_do_not_load_week_19_again_after_the_run(folder, monkeypatch):
    """Live, on 2026-12-30: the run had loaded week 13's `agente`, and loading week 19's eval again failed."""
    E = RUN.OPT.linea_base()._eval_aws()
    (folder / "crudo_eval.json").write_text(json.dumps(raw([row(t["id"]) for t in E.tareas_ci()])), encoding="utf-8")

    def after_the_run(argv, corrida):
        monkeypatch.setattr(RUN.OPT, "linea_base", lambda: pytest.fail("week 19 is loaded again after the run"))
        return 0
    LB = RUN.OPT.linea_base()
    monkeypatch.setattr(LB, "main", after_the_run)
    monkeypatch.setattr(RUN.OPT, "linea_base", lambda: LB)
    assert RUN.main(["--yes"]) == 1                                            # the approval check is missing
    assert json.loads((folder / "verdicts.json").read_text(encoding="utf-8"))["language"]["status"] == "closed"


def test_the_baseline_is_the_optimized_run_of_week_20():
    base = RUN.baseline()
    assert len(base) == 20 and sum(base.values()) == 16


def test_after_the_live_run_the_verdicts_are_written_and_a_failed_run_keeps_its_code(folder, monkeypatch):
    calls = []

    class Fake:
        _eval_aws = staticmethod(lambda: SimpleNamespace(regla_semana10="rule"))

        @staticmethod
        def main(argv, corrida):
            calls.append((argv, corrida))
            return 0
    monkeypatch.setattr(RUN.OPT, "linea_base", lambda: Fake)
    monkeypatch.setattr(RUN, "run_settings", lambda LB: "settings")
    monkeypatch.setattr(RUN, "report", lambda rule: 5 if rule == "rule" else pytest.fail("another rule"))
    assert RUN.main(["--yes"]) == 5 and calls == [(["--si"], "settings")]
    monkeypatch.setattr(Fake, "main", staticmethod(lambda argv, corrida: 7))
    assert RUN.main(["--yes"]) == 7
