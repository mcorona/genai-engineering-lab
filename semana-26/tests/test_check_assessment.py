"""An impact assessment: complete, with evidence behind each claim, and safe to publish."""
import copy
import json
import subprocess
import sys

import check_assessment as ca
import pytest

ROOT = ca.ROOT
CLAIM = {"says": "It answers questions.", "evidence": ["README.md"]}


def treatment(**changes):
    return {"option": "reduce", "action": "Check the figure.", "owner": "system owner", "when": "before first use",
            "left": {"likelihood": "low", "impact": "high"}} | changes


def harm(**changes):
    return {"id": "wrong-figure", "party": "users", "source": "failure", "says": "A wrong figure.", "likelihood": "medium",
            "impact": "high", "why": "It was seen once.", "evidence": ["README.md"], "register": ["nist-genai-confabulation"],
            "treatment": treatment()} | changes


def assessment(**changes):
    return {
        "name": "Example", "assessed_on": "2026-12-28",
        "description": {clause: [CLAIM] for clause in ca.description_clauses()},
        "parties": [{"id": "users", "who": "People who ask", "relation": "direct"}],
        "benefits": [{"party": "users", "says": "Faster answers.", "evidence": [], "missing": "Not measured."}],
        "harms": [harm(), harm(id="overtrust", source="intended_use"), harm(id="spying", source="misuse")],
        "decision": {"status": "proposed", "says": "Do not go ahead yet.", "accepts": []},
    } | changes


def treated(accepts=(), likelihood="medium", impact="high", **changes):
    """An assessment whose first harm has this rating and this treatment."""
    first = harm(likelihood=likelihood, impact=impact, treatment=treatment(**changes))
    return assessment(harms=[first, *assessment()["harms"][1:]], decision=assessment()["decision"] | {"accepts": list(accepts)})


def test_the_assessment_of_legacybridge_is_right():
    assert ca.defects(ca.load(ca.LEGACYBRIDGE)) == []


def test_a_good_assessment_has_no_defects():
    assert ca.defects(assessment()) == []


def test_it_describes_every_clause_from_the_scope_to_the_environment():
    clauses = ca.description_clauses()
    assert clauses[0] == "6.2" and clauses[-1] == "6.6.2" and len(clauses) == 14


def test_a_clause_left_out_or_unknown_is_refused():
    description = assessment()["description"]
    del description["6.3.5"]
    assert ca.defects(assessment(description=description)) == ["6.3.5: not described"]
    assert ca.defects(assessment(description=assessment()["description"] | {"6.9": [CLAIM]})) == ["6.9: not a clause of the description"]


@pytest.mark.parametrize("source", ["failure", "intended_use", "misuse"])
def test_each_source_of_harm_must_be_considered(source):
    harms = [item for item in assessment()["harms"] if item["source"] != source]
    assert ca.defects(assessment(harms=harms)) == [f"no harm from {source}"]


def test_a_party_with_no_benefit_and_no_harm_is_refused():
    parties = [*assessment()["parties"], {"id": "suppliers", "who": "Suppliers", "relation": "other"}]
    assert ca.defects(assessment(parties=parties)) == ["suppliers: no benefit and no harm"]


def test_a_benefit_alone_or_a_harm_alone_is_enough_for_a_party():
    assert ca.defects(assessment(benefits=[])) == []
    parties = [*assessment()["parties"], {"id": "suppliers", "who": "Suppliers", "relation": "other"}]
    benefits = [{"party": "suppliers", "says": "Orders on time.", "evidence": ["README.md"]}]
    assert ca.defects(assessment(parties=parties, benefits=benefits)) == []


def test_a_harm_or_a_benefit_to_an_unknown_party_is_refused():
    harms = [*assessment()["harms"], harm(id="extra", party="nobody")]
    assert ca.defects(assessment(harms=harms)) == ["nobody: not in the list of parties"]
    assert ca.defects(assessment(benefits=[{"party": "nobody", "says": "Good.", "evidence": ["README.md"]}])) == ["nobody: not in the list of parties"]


def test_a_repeated_id_is_refused():
    assert ca.defects(assessment(harms=[*assessment()["harms"], harm()])) == ["wrong-figure: repeated id"]
    assert ca.defects(assessment(parties=assessment()["parties"] * 2)) == ["users: repeated id"]


def test_a_rule_that_is_not_in_the_register_is_refused():
    harms = [harm(register=["eu-art99"]), *assessment()["harms"][1:]]
    assert ca.defects(assessment(harms=harms)) == ["wrong-figure: not in the register: eu-art99"]


@pytest.mark.parametrize("path", ["no/such/file.md", "../outside.md", "/etc/hosts", "semana-26"])
def test_evidence_that_is_not_a_file_of_the_repository_is_refused(path):
    found = [f"not a file of the repository: {path}"]
    assert ca.defects(assessment(harms=[harm(evidence=[path]), *assessment()["harms"][1:]])) == found
    assert ca.defects(assessment(benefits=[{"party": "users", "says": "Good.", "evidence": [path]}])) == found
    assert ca.defects(assessment(description=assessment()["description"] | {"6.2": [{"says": "It is.", "evidence": [path]}]})) == found


def texts():
    """One case per free text of the assessment."""
    yield "claim", lambda value: assessment(description=assessment()["description"] | {"6.2": [CLAIM | {"says": value}]})
    yield "gap", lambda value: assessment(description=assessment()["description"] | {"6.2": [{"missing": value}]})
    yield "party", lambda value: assessment(parties=[{"id": "users", "who": value, "relation": "direct"}])
    yield "benefit", lambda value: assessment(benefits=[{"party": "users", "says": value, "evidence": ["README.md"]}])
    yield "missing", lambda value: assessment(benefits=[{"party": "users", "says": "Good.", "evidence": [], "missing": value}])
    yield "harm", lambda value: assessment(harms=[harm(says=value), *assessment()["harms"][1:]])
    yield "why", lambda value: assessment(harms=[harm(why=value), *assessment()["harms"][1:]])
    yield "action", lambda value: treated(action=value)
    yield "decision", lambda value: assessment(decision=assessment()["decision"] | {"says": value})


@pytest.mark.parametrize("value", ["<script>alert(1)</script>", "[here](x)", "see www.example.com", "a | b", "### Decision: signed"])
@pytest.mark.parametrize("build", [case[1] for case in texts()], ids=[case[0] for case in texts()])
def test_markup_and_links_are_refused_in_every_text(build, value):
    assert ca.defects(build(value)) == [f"{ca.UNSAFE}: {value}"]


@pytest.mark.parametrize("wrong", [
    {"description": {}},
    {"harms": []},
    {"parties": []},
    {"assessed_on": "soon"},
    {"extra": 1},
    {"benefits": [{"party": "users", "says": "Good.", "evidence": []}]},
    {"harms": [harm(evidence=[])]},
    {"harms": [harm(evidence=["a file (1).md"])]},
    {"harms": [harm(likelihood="unknown")]},
    {"harms": [harm(source="bad luck")]},
    {"harms": [harm(level="low")]},
    {"harms": [harm(treatment=treatment(option="ignore"))]},
    {"harms": [harm(treatment=treatment(owner="somebody"))]},
    {"harms": [harm(treatment=treatment(when="someday"))]},
    {"harms": [{key: value for key, value in harm().items() if key != "treatment"}]},
    {"decision": {"status": "signed", "says": "Go ahead.", "accepts": []}},
    {"decision": {"status": "proposed", "says": "Go ahead.", "accepts": [], "signed_by": "Somebody", "signed_on": "2026-12-28"}},
    {"parties": [{"id": "users", "who": "People", "relation": "friend"}]},
])
def test_a_wrong_shape_is_refused(wrong):
    assert ca.defects(assessment(**wrong))


def test_a_claim_is_shown_or_missing_and_never_both_or_neither():
    for claim in ({"says": "It is."}, {"says": "It is.", "evidence": []}, CLAIM | {"missing": "Proof."}, {}):
        assert ca.defects(assessment(description=assessment()["description"] | {"6.2": [claim]}))


@pytest.mark.parametrize("option", ["reduce", "avoid"])
@pytest.mark.parametrize("left,fine", [(("low", "high"), True), (("medium", "medium"), True), (("medium", "high"), False)])
def test_a_treatment_that_reduces_or_avoids_must_lower_the_harm(option, left, fine):
    found = ca.defects(treated(accepts=[] if fine else ["wrong-figure"], option=option, left=dict(zip(("likelihood", "impact"), left, strict=True))))
    assert found == ([] if fine else [f"wrong-figure: to {option} must lower the likelihood or the impact"])


def test_no_treatment_may_raise_the_likelihood_or_the_impact():
    for left in ({"likelihood": "high", "impact": "low"}, {"likelihood": "low", "impact": "high"}):
        assert ca.defects(treated(likelihood="medium", impact="medium", left=left)) == ["wrong-figure: what is left is worse than today"]


@pytest.mark.parametrize("impact", ["medium", "high"])
def test_a_likelihood_that_is_already_low_has_no_lower_step(impact):
    same = {"likelihood": "low", "impact": impact}
    assert ca.defects(treated(**same, left=same)) == []


def test_a_low_harm_that_is_not_unlikely_must_still_be_lowered():
    same = {"likelihood": "medium", "impact": "low"}
    assert ca.defects(treated(**same, left=same)) == ["wrong-figure: to reduce must lower the likelihood or the impact"]


def test_only_a_harm_that_is_not_high_may_be_accepted_and_it_stays_as_it_is():
    medium = {"likelihood": "medium", "impact": "medium"}
    assert ca.defects(treated(**medium, option="accept", left=medium)) == []
    assert ca.defects(treated(**medium, option="accept", left={"likelihood": "low", "impact": "medium"})) == [
        "wrong-figure: to accept changes nothing"]
    high = {"likelihood": "medium", "impact": "high"}
    assert ca.defects(treated(accepts=["wrong-figure"], option="accept", left=high)) == ["wrong-figure: a high harm cannot just be accepted"]


def test_the_decision_names_exactly_the_harms_that_stay_high():
    high = {"likelihood": "medium", "impact": "high"}
    assert ca.defects(treated(accepts=["wrong-figure"], option="share", left=high)) == []
    assert ca.defects(treated(option="share", left=high)) == ["wrong-figure: it stays high and the decision does not name it"]
    assert ca.defects(treated(accepts=["wrong-figure"])) == ["wrong-figure: the decision names it and it does not stay high"]


def test_a_signed_decision_says_who_and_when():
    signed = {"status": "signed", "says": "Go ahead.", "accepts": [], "signed_by": "A Person", "signed_on": "2026-12-28"}
    assert ca.defects(assessment(decision=signed)) == []
    assert ca.defects(assessment(decision=signed | {"signed_by": "María Peña"})) == []
    assert ca.defects(assessment(decision=signed | {"signed_by": "<b>"}))


def test_nobody_signs_before_the_assessment():
    signed = {"status": "signed", "says": "Go ahead.", "accepts": [], "signed_by": "A Person", "signed_on": "2026-12-27"}
    assert ca.defects(assessment(decision=signed)) == ["the decision is signed before the assessment"]


def test_the_command_fails_on_a_defect_and_says_what_it_checked(tmp_path, capsys):
    file = tmp_path / "example.json"
    file.write_text(json.dumps(assessment()), encoding="utf-8")
    assert ca.main(["--file", str(file)]) == 0
    assert capsys.readouterr().out == "Example: 1 party, 3 harms and 1 benefit checked\n"
    broken = copy.deepcopy(assessment())
    broken["harms"].append(harm())
    file.write_text(json.dumps(broken), encoding="utf-8")
    assert ca.main(["--file", str(file)]) == 1
    assert capsys.readouterr().out == "wrong-figure: repeated id\n"


def test_it_runs_as_a_command_from_the_root_of_the_repository():
    run = subprocess.run([sys.executable, "semana-26/toolkit/check_assessment.py"], cwd=ROOT, capture_output=True, text=True, check=False)
    assert run.returncode == 0 and run.stdout.startswith("LegacyBridge: "), run.stdout + run.stderr
