"""The CI subset of the spikes: the task ids are read from week 13's eval_ci.py, as data ($0)."""
import ast
import re

from conftest import S15

from eval.spikes import tareas_ci


def test_las_tareas_del_ci_son_las_de_la_semana_13():
    fuente = (S15.parent / "semana-13" / "ci" / "eval_ci.py").read_text(encoding="utf-8")
    ids = ast.literal_eval(re.search(r"TAREAS_CI = (\[.*?\])", fuente).group(1))
    tareas = tareas_ci()
    assert sorted({t["id"].rsplit("-", 1)[0] for t in tareas}) == sorted(ids)
    assert len(tareas) >= len(ids)
