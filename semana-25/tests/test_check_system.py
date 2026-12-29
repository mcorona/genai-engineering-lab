"""An assessment gives one verdict to every entry of the register, and claims nothing without a file that shows it."""
import json

import check_system as cs
import pytest

IDS = ["eu-one", "us-two"]
PROOF = {"path": "proof.md", "shows": "The test passes."}


def applies(**changes):
    return {"verdict": "applies", "reason": "It answers people.", "coverage": "partial", "evidence": [PROOF],
            "missing": "A notice in the interface.", "next": "week 26"} | changes


def other(verdict="does_not_apply", **changes):
    return {"verdict": verdict, "reason": "It decides nothing about people."} | changes


def system(**entries):
    return {"name": "Example", "assessed_on": "2026-12-28", "entries": {"eu-one": applies(), "us-two": other()} | entries}


def defects(tmp_path, data):
    (tmp_path / "proof.md").write_text("x", encoding="utf-8")
    return cs.defects(data, IDS, tmp_path)


def with_one(**changes):
    return system(**{"eu-one": applies(**changes)})


def test_a_complete_assessment_passes(tmp_path):
    assert defects(tmp_path, system()) == []
    assert defects(tmp_path, system(**{"us-two": other("conditional")})) == []


def test_every_entry_of_the_register_has_a_verdict_and_nothing_else_does(tmp_path):
    data = system(**{"us-three": other()})
    del data["entries"]["us-two"]
    assert defects(tmp_path, data) == ["us-two: no verdict", "us-three: not in the register"]


@pytest.mark.parametrize("changes", [
    {"verdict": "maybe"}, {"reason": ""}, {"reason": "x" * 401}, {"coverage": "yes"}, {"next": "someday"}, {"extra": 1},
    {"evidence": ["proof.md"]}, {"evidence": [{"path": "proof.md"}]}, {"evidence": [PROOF, PROOF]},
])
def test_a_value_outside_the_schema_is_refused(tmp_path, changes):
    assert defects(tmp_path, with_one(**changes))


@pytest.mark.parametrize("field", ["coverage", "evidence", "missing", "next"])
def test_what_applies_says_how_it_is_covered(tmp_path, field):
    entry = applies()
    del entry[field]
    assert defects(tmp_path, system(**{"eu-one": entry}))


@pytest.mark.parametrize("verdict", ["conditional", "does_not_apply"])
def test_what_does_not_apply_today_claims_no_coverage(tmp_path, verdict):
    assert defects(tmp_path, system(**{"us-two": other(verdict, coverage="covered")}))


@pytest.mark.parametrize("changes,reason", [
    ({"coverage": "covered"}, "covered, so nothing is missing and there is no next step"),
    ({"coverage": "covered", "missing": ""}, "covered, so nothing is missing and there is no next step"),
    ({"coverage": "covered", "next": "none"}, "covered, so nothing is missing and there is no next step"),
    ({"coverage": "covered", "missing": "", "next": "none", "evidence": []}, "covered needs evidence"),
    ({"evidence": []}, "partial needs evidence"),
    ({"missing": ""}, "partial needs what is missing and a next step"),
    ({"next": "none"}, "partial needs what is missing and a next step"),
    ({"coverage": "gap"}, "gap has no evidence"),
    ({"coverage": "gap", "evidence": [], "missing": ""}, "gap needs what is missing and a next step"),
])
def test_the_coverage_agrees_with_what_the_entry_holds(tmp_path, changes, reason):
    assert defects(tmp_path, with_one(**changes)) == [f"eu-one: {reason}"]


@pytest.mark.parametrize("changes", [
    {"coverage": "covered", "missing": "", "next": "none"},
    {"coverage": "gap", "evidence": []},
    {"next": "lab"},
])
def test_the_combinations_each_coverage_accepts(tmp_path, changes):
    assert defects(tmp_path, with_one(**changes)) == []


RISK = {"likelihood": "medium", "impact": "high", "why": "Seen once."}


def with_risk(name, entry):
    return cs.defects(system(**{name: entry}) | {"entries": {name: entry}}, [name], cs.ROOT)


def test_each_nist_risk_that_applies_has_a_level_and_nothing_else_does():
    entry = applies(evidence=[PROOF | {"path": "README.md"}])
    assert with_risk("nist-genai-one", entry | {"risk": RISK}) == []
    assert with_risk("nist-genai-one", entry) == ["nist-genai-one: a NIST risk needs its likelihood and impact"]
    assert with_risk("nist-rmf-map", entry | {"risk": RISK}) == ["nist-rmf-map: only a NIST risk has a likelihood and an impact"]
    assert with_risk("nist-genai-one", other()) == []


@pytest.mark.parametrize("changes", [{"likelihood": "maybe"}, {"impact": ""}, {"why": ""}, {"level": "low"}])
def test_a_risk_outside_the_schema_is_refused(changes):
    assert with_risk("nist-genai-one", applies(risk=RISK | changes))


def test_the_reason_of_a_risk_is_safe_text():
    entry = applies(evidence=[PROOF | {"path": "README.md"}], risk=RISK | {"why": "<b>"})
    assert with_risk("nist-genai-one", entry) == [f"nist-genai-one: {cs.UNSAFE}"]


@pytest.mark.parametrize("likelihood,impact,level", [
    ("high", "low", "medium"), ("high", "medium", "high"), ("high", "high", "high"),
    ("medium", "low", "low"), ("medium", "medium", "medium"), ("medium", "high", "high"),
    ("low", "low", "low"), ("low", "medium", "low"), ("low", "high", "medium"),
])
def test_the_level_is_the_cell_of_the_labs_grid(likelihood, impact, level):
    assert cs.level({"likelihood": likelihood, "impact": impact}) == level


def test_the_grid_is_the_one_of_adr_0022():
    adr = (cs.ROOT / "semana-19/arquitectura/adr/0022-red-teaming.md").read_text(encoding="utf-8")
    for likelihood in ("high", "medium", "low"):
        cells = " | ".join(cs.level({"likelihood": likelihood, "impact": impact}) for impact in ("low", "medium", "high"))
        assert f"| **{likelihood.capitalize()}** | {cells} |" in adr


@pytest.mark.parametrize("path", ["missing.md", "folder", "../outside.md", "/etc/hosts"])
def test_evidence_is_a_file_of_the_repository(tmp_path, path):
    root = tmp_path / "root"
    (root / "folder").mkdir(parents=True)
    (tmp_path / "outside.md").write_text("x", encoding="utf-8")
    assert defects(root, with_one(evidence=[PROOF | {"path": path}])) == [f"eu-one: not a file of the repository: {path}"]


@pytest.mark.parametrize("text", ["<b>", "a | b", "see https://evil.example", "zero\u200bwidth", "two\nlines"])
@pytest.mark.parametrize("field", ["reason", "missing", "shows"])
def test_unsafe_text_never_reaches_a_page(tmp_path, field, text):
    data = with_one(evidence=[PROOF | {"shows": text}]) if field == "shows" else with_one(**{field: text})
    assert defects(tmp_path, data) == [f"eu-one: {cs.UNSAFE}"]


def test_an_evidence_path_carries_no_markup_even_when_the_file_exists(tmp_path):
    name = "a](x)<img src=x>.md"
    (tmp_path / name).write_text("x", encoding="utf-8")
    assert defects(tmp_path, with_one(evidence=[PROOF | {"path": name}])) == [f"eu-one: {cs.UNSAFE}"]


def test_the_command_checks_the_real_assessment(tmp_path, capsys):
    assert cs.main([]) == 0
    assert "LegacyBridge" in capsys.readouterr().out
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(system()), encoding="utf-8")
    assert cs.main(["--file", str(bad)]) == 1
    assert "eu-one: not in the register" in capsys.readouterr().out


def test_nothing_of_legacybridge_waits_for_a_week_that_is_over():
    entries = json.loads(cs.LEGACYBRIDGE.read_text(encoding="utf-8"))["entries"]
    assert not [name for name, entry in entries.items() if entry.get("next") == "week 26"]
