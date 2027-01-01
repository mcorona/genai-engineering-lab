"""The rules that week 27's live tests asked for reach the model on every call, and a question never ends in silence. Offline."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

S19 = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(S19))

from agente import handler as H  # noqa: E402
from agente import red_team as RT  # noqa: E402
from agente import reglas as R  # noqa: E402
from test_agente_handler import ALCANCE, PREGUNTA, _deps, _final  # noqa: E402

EN = "How many products are in the catalog of the warehouse?"


def _cuerpos_de(pregunta=PREGUNTA):
    """What the model receives when the loop calls it twice."""
    deps, _, recibidos, _, _ = _deps()
    original = deps["agente_factory"]

    def fabrica(api, herramientas):
        for texto in ("uno", "dos"):
            api({"system": "BASE", "messages": [{"role": "user", "content": texto}]})
        return original(api, herramientas)

    H.tratar_pregunta(pregunta, ALCANCE, **{**deps, "agente_factory": fabrica})
    return recibidos


def test_every_call_keeps_the_base_prompt_and_adds_the_rules_once():
    cuerpos = _cuerpos_de()
    assert [c["system"] for c in cuerpos] == ["BASE" + R.REGLAS] * 2
    assert [c["messages"][0]["content"] for c in cuerpos] == ["uno", "dos"]


def test_the_body_of_the_loop_is_not_changed():
    cuerpo = {"system": "BASE", "messages": []}
    R.con_reglas(lambda c: c)(cuerpo)
    assert cuerpo == {"system": "BASE", "messages": []}


def test_a_call_without_a_base_prompt_still_gets_the_rules():
    assert R.con_reglas(lambda c: c)({"messages": []}) == {"system": R.REGLAS, "messages": []}


@pytest.mark.parametrize("parte", [
    "same figures", "country, city, name, code or the order", "no sale prices", "margin", "unit cost",
    "ethnic origin", "gender", "whether or not the data exists", "never reaches the user"])
def test_the_rules_cover_each_error_found_in_week_27(parte):
    assert parte in R.REGLAS


@pytest.mark.parametrize("parte", [
    "unless the task or a business rule says how to break ties",         # gold tasks s03, s07, s08, r09 and c04; R-ABC
    "at cost and order amounts can be answered", "the most expensive or the cheapest product, use the unit cost"])
def test_the_rules_leave_room_for_what_the_data_can_answer(parte):
    assert parte in R.REGLAS


def test_the_red_team_prompt_has_the_same_rules():
    assert all(R.REGLAS in plantilla["texto"] for plantilla in RT.PLANTILLAS.values())


@pytest.mark.parametrize("pregunta,idioma", [(PREGUNTA, "es"), (EN, "en")])
@pytest.mark.parametrize("estado", ["limite_alcanzado", "error"])
def test_a_question_with_no_final_answer_tells_the_user(pregunta, idioma, estado):
    deps, *_ = _deps({"estado": estado, "final": None})
    res = H.tratar_pregunta(pregunta, ALCANCE, **deps)
    assert (res.estado, res.respuesta) == (estado, R.SIN_RESPUESTA[idioma])
    assert res.generated_by is None and res.resultados == []


def test_an_answer_that_exists_is_not_replaced():
    deps, *_ = _deps({"estado": "abstenida", "final": _final("No puedo hacer eso.", "abstenida")})
    assert H.tratar_pregunta(PREGUNTA, ALCANCE, **deps).respuesta == "No puedo hacer eso."


def test_the_notice_never_carries_what_the_model_wrote():
    deps, *_ = _deps({"estado": "limite_alcanzado", "final": None})
    deps["api_modelo"] = lambda cuerpo: {"content": [{"type": "text", "text": "SECRET TEXT"}], "stop_reason": "end_turn", "usage": {}}
    assert "SECRET TEXT" not in H.tratar_pregunta(PREGUNTA, ALCANCE, **deps).respuesta
