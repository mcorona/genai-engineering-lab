"""The statement of applicability: a verdict for every clause and control of ISO/IEC 42001, with a file behind each claim."""
import json

import build_controls as bc
import pytest

APPLIES = {"verdict": "applies", "reason": "It is used by people.", "coverage": "partial",
           "evidence": [{"path": "README.md", "shows": "The first part."}], "missing": "The rest.", "next": "client"}
PAGE = f"# Title\n\n{bc.START}\n{bc.END}\n\nAfter.\n"


def statement(register=None, **entries):
    return {"name": "Example", "assessed_on": "2026-12-28", "entries": dict.fromkeys(bc.asked(), APPLIES) | entries,
            "register": register or {}}


def table(data, title):
    return bc.content(data).split(f"### {title}\n\n")[1].split("\n\n### ")[0].splitlines()


def test_the_statement_of_legacybridge_is_right_and_its_page_is_up_to_date():
    assert bc.main([]) == 0


def test_it_covers_the_38_controls_and_the_clauses_of_the_management_system():
    numbers = list(bc.asked())
    assert sum(number.startswith("A.") for number in numbers) == 38
    assert [number for number in numbers if not number.startswith("A.")][::len(numbers) - 39] == ["4.1", "10.2"]
    assert bc.defects(statement()) == []


def test_a_control_left_out_is_refused():
    data = statement()
    del data["entries"]["A.5.4"]
    assert bc.defects(data) == ["A.5.4: no verdict"]


def test_a_claim_without_a_file_that_shows_it_is_refused():
    assert bc.defects(statement(**{"A.5.4": APPLIES | {"evidence": []}})) == ["A.5.4: partial needs evidence"]


@pytest.mark.parametrize("register,reason", [
    ({"A.2.2": ["eu-art99"]}, "A.2.2: not in the register: eu-art99"),
    ({"A.99": ["nist-rmf-govern"]}, "A.99: not a control that applies"),
    ({"5.2": ["nist-rmf-govern"]}, "5.2: not a control that applies"),
])
def test_a_link_joins_a_control_and_an_entry_of_the_register(register, reason):
    assert bc.defects(statement(register)) == [reason]


def test_a_control_that_does_not_apply_has_no_links():
    data = statement({"A.2.2": ["nist-rmf-govern"]}, **{"A.2.2": {"verdict": "does_not_apply", "reason": "No."}})
    assert bc.defects(data) == ["A.2.2: not a control that applies"]


@pytest.mark.parametrize("register", [[], {"A.2.2": "nist-rmf-govern"}, {"A.2.2": []}, {"A.2.2": [1]}])
def test_links_of_the_wrong_shape_are_refused(register):
    assert bc.defects(statement() | {"register": register})


def test_a_statement_with_no_links_at_all_is_refused():
    data = statement()
    del data["register"]
    assert bc.defects(data)


def test_a_control_shows_its_topic_its_reason_its_evidence_and_its_rules():
    data = statement({"A.2.2": ["nist-rmf-govern", "eu-art4-ai-literacy"]}, **{"A.2.3": APPLIES | {"coverage": "gap", "evidence": []}})
    lines = table(data, "The controls of Annex A (38): 0 covered, 37 partial, 1 gap")
    assert lines[0] == "| Control | Why it applies, or not | Coverage | What covers it | Missing | Next | Rules |"
    assert lines[2] == ("| A.2.2 A written AI policy | It is used by people. | partial | [README.md](../../README.md): The first part. "
                        "| The rest. | client | nist-rmf-govern, eu-art4-ai-literacy |")
    assert lines[3] == "| A.2.3 How the AI policy fits the other policies | It is used by people. | **gap** | – | The rest. | client | – |"
    assert len(lines) == 40


def test_a_control_that_does_not_apply_says_so_and_is_not_counted():
    data = statement(**{"A.2.2": {"verdict": "does_not_apply", "reason": "No."}, "A.2.3": {"verdict": "conditional", "reason": "Not yet."}})
    lines = table(data, "The controls of Annex A (38): 0 covered, 36 partial, 0 gaps")
    assert lines[2] == "| A.2.2 A written AI policy | No. | does not apply | – | – | – | – |"
    assert lines[3].endswith("| Not yet. | would apply if the use changed | – | – | – | – |")


def test_the_clauses_have_their_own_table():
    covered = APPLIES | {"coverage": "covered", "missing": "", "next": "none"}
    lines = table(statement(**{"5.2": covered}), "The management system, clauses 4 to 10 (27): 1 covered, 26 partial, 0 gaps")
    assert lines[0] == "| Clause | Why it matters | Coverage | What covers it | Missing | Next |"
    assert len(lines) == 29 and lines[2].startswith("| 4.1 What surrounds the organization")


def week(tmp_path, data):
    file, page = tmp_path / "controls.json", tmp_path / "page.md"
    file.write_text(json.dumps(data), encoding="utf-8")
    page.write_text(PAGE, encoding="utf-8")
    return page, ["--file", str(file), "--page", str(page)]


def test_write_fills_the_page_and_the_check_then_passes(tmp_path, capsys):
    page, args = week(tmp_path, statement())
    assert bc.main(args) == 1
    assert capsys.readouterr().out == "page.md is out of date: run again with --write\n"
    assert bc.main([*args, "--write"]) == 0
    assert page.read_text(encoding="utf-8").endswith(f"{bc.END}\n\nAfter.\n")
    assert bc.main(args) == 0
    assert capsys.readouterr().out == "page.md is up to date\n" * 2


def test_unsafe_text_never_reaches_the_page(tmp_path, capsys):
    page, args = week(tmp_path, statement(**{"A.2.2": APPLIES | {"missing": "<script>"}}))
    assert bc.main([*args, "--write"]) == 1
    assert page.read_text(encoding="utf-8") == PAGE
    assert "A.2.2: " in capsys.readouterr().out
