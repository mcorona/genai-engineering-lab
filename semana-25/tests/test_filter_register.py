"""The questionnaire sorts the register for one company, and says so when an answer is missing instead of guessing."""
import json

import filter_register as fr
import pytest

QUESTIONS = [
    {"id": "market", "text": "Where?", "options": {"eu": "Europe", "texas": "Texas"}},
    {"id": "role", "text": "What?", "options": {"use": "Uses it", "offer": "Offers it"}},
]
RULES = {"groups": {"any_role": ["role.use", "role.offer"]},
         "entries": {"eu-one": ["market.eu", "any_role"], "nist-two": [], "us-three": ["market.texas", ["role.offer"]]}}
IDS = ["eu-one", "nist-two", "us-three"]


def answers(**changes):
    return {"name": "Example", "about": "A test.", "answers": {"market": ["eu"], "role": ["use"]} | changes}


def result(**changes):
    return fr.sort_entries(RULES, answers(**changes)["answers"])


def test_an_entry_reaches_the_company_when_every_condition_holds():
    assert result() == {"eu-one": "yes", "nist-two": "yes", "us-three": "no"}
    assert result(market=["texas"], role=["offer"]) == {"eu-one": "no", "nist-two": "yes", "us-three": "yes"}


def test_an_unsure_answer_asks_unless_another_one_already_rules_the_entry_out():
    assert result(role=None) == {"eu-one": "ask", "nist-two": "yes", "us-three": "no"}
    assert result(market=None) == {"eu-one": "ask", "nist-two": "yes", "us-three": "no"}
    assert result(market=None, role=None) == {"eu-one": "ask", "nist-two": "yes", "us-three": "ask"}


def test_one_known_option_is_enough_in_a_condition_with_two_questions():
    rules = {"groups": {}, "entries": {"eu-one": [["market.eu", "role.offer"]]}}
    assert fr.sort_entries(rules, {"market": ["eu"], "role": None}) == {"eu-one": "yes"}


@pytest.mark.parametrize("rules,reason", [
    ({"entries": {name: RULES["entries"][name] for name in IDS[:2]}}, "us-three: no rule"),
    ({"entries": RULES["entries"] | {"us-ghost": []}}, "us-ghost: not in the register"),
    ({"entries": RULES["entries"] | {"eu-one": ["market.mars"]}}, "eu-one: unknown option or group: market.mars"),
    ({"entries": RULES["entries"] | {"eu-one": [["role.use", "nobody"]]}}, "eu-one: unknown option or group: nobody"),
    ({"entries": RULES["entries"] | {"eu-one": [[]]}}, "eu-one: an empty condition can never hold"),
    ({"groups": {"any_role": ["role.sell"]}}, "any_role: unknown option or group: role.sell"),
])
def test_a_rule_that_disagrees_with_the_questions_or_the_register_is_refused(rules, reason):
    assert reason in fr.rule_defects(QUESTIONS, RULES | rules, IDS)


def test_a_group_nobody_uses_is_refused():
    assert fr.rule_defects(QUESTIONS, RULES | {"groups": RULES["groups"] | {"spare": ["role.use"]}}, IDS) == ["spare: no rule uses it"]


def test_unsafe_text_in_a_question_is_refused():
    bad = [QUESTIONS[0] | {"text": "<b>"}, QUESTIONS[1] | {"options": {"use": "a | b", "offer": "x"}}]
    assert fr.rule_defects(bad, RULES, IDS) == [f"market: {fr.UNSAFE}", f"role: {fr.UNSAFE}"]


@pytest.mark.parametrize("data,reason", [
    ([], "the answers need a name, a description and one answer per question"),
    ({"name": "x", "answers": {}}, "the answers need a name, a description and one answer per question"),
    (answers() | {"answers": {"market": ["eu"]}}, "the answers need a name, a description and one answer per question"),
    (answers() | {"answers": ["market", "role"]}, "the answers need a name, a description and one answer per question"),
    (answers(extra=[]), "the answers need a name, a description and one answer per question"),
    (answers(market=["mars"]), "market: unknown answer"),
    (answers(market="eu"), "market: unknown answer"),
    (answers(market=[["eu"]]), "market: unknown answer"),
    (answers(market=[]), "market: choose an option, or null when unsure"),
    (answers() | {"name": "<script>"}, fr.UNSAFE),
    (answers() | {"about": 7}, fr.UNSAFE),
])
def test_a_wrong_answer_file_is_refused(data, reason):
    assert fr.answer_defects(QUESTIONS, data) == [reason]


@pytest.mark.parametrize("changes", [{}, {"market": None}, {"role": ["use", "offer"]}])
def test_a_right_answer_file_passes(changes):
    assert fr.answer_defects(QUESTIONS, answers(**changes)) == []


def test_none_excludes_the_other_options():
    questions = [QUESTIONS[0] | {"options": {"eu": "Europe", "none": "None"}}]
    data = {"name": "x", "about": "y", "answers": {"market": ["eu", "none"]}}
    assert fr.answer_defects(questions, data) == ["market: none goes alone"]


def profile(name):
    return json.loads((fr.FOLDER / "profiles" / f"{name}.json").read_text(encoding="utf-8"))["answers"]


def reaches(name, state="yes"):
    return {entry for entry, found in fr.sort_entries(fr.RULES, profile(name)).items() if found == state}


def test_legacybridge_gets_exactly_what_its_classification_says():
    system = json.loads((fr.FOLDER.parent / "systems" / "legacybridge.json").read_text(encoding="utf-8"))["entries"]
    assert reaches("legacybridge") == {name for name, entry in system.items() if entry["verdict"] == "applies"}
    assert not reaches("legacybridge", "ask")


def test_the_hr_company_gets_the_hiring_duties_and_a_question_about_the_ccpa():
    found = reaches("fictional-hr-saas")
    assert {"eu-art26-human-oversight", "eu-art16-conformity-before-market", "us-co-human-review", "us-co-developer-documentation",
            "us-nyc-bias-audit", "eu-art50-tell-people-it-is-ai"} <= found
    assert not found & {"us-il-notice", "us-tx-discrimination", "eu-art53-model-documentation", "us-ca-ab2013-training-data"}
    assert {name for name in reaches("fictional-hr-saas", "ask") if name.startswith("us-")} == {
        "us-ca-ab2013-training-data", "us-ca-ccpa-pre-use-notice", "us-ca-ccpa-opt-out", "us-ca-ccpa-access", "us-ca-ccpa-risk-assessment"}


def test_the_manufacturer_gets_only_texas_and_the_voluntary_framework():
    assert {name for name in reaches("fictional-manufacturer") if not name.startswith("nist-")} == {
        "us-tx-prohibited-intent", "us-tx-discrimination"}


def company(**answers):
    nothing = {"market": ["other"], "role": ["use"], "people": ["employees"], "decision": ["none"], "weight": ["none"], "output": ["text"],
               "company": ["none"], "model": ["none"]}
    return {name for name, state in fr.sort_entries(fr.RULES, nothing | answers).items() if state == "yes"}


@pytest.mark.parametrize("answers,expected", [
    # A frontier lab in New York City is also in New York State.
    ({"market": ["nyc"], "model": ["frontier_large"]}, {"us-ny-raise-framework", "us-ny-raise-incidents", "us-ny-raise-disclosure-statement"}),
    # A Texas hospital whose own staff operate the AI.
    ({"market": ["texas"], "company": ["health_care"]}, {"us-tx-disclosure"}),
    # A Utah clinic's bot, and a shop's bot under its own name.
    ({"market": ["utah"], "people": ["patients"]}, {"us-ut-on-request", "us-ut-regulated-occupations"}),
    ({"market": ["utah"], "role": ["offer"], "people": ["consumers"]}, {"us-ut-on-request"}),
    # A U.S. reseller of a hiring tool.
    ({"market": ["colorado"], "role": ["distribute"], "decision": ["employment"], "weight": ["influences"]}, {"us-co-developer-documentation"}),
    # An image generator that anyone can sign up for, used at work.
    ({"market": ["california"], "role": ["offer"], "output": ["media"], "company": ["public_access"]},
     {"us-ca-ab2013-training-data", "us-ca-sb942-detection-tool", "us-ca-sb942-latent-disclosure", "us-ca-sb942-licensees"}),
    # Emergency triage, emotion recognition and biometric access control for staff, in the EU.
    ({"market": ["eu"], "decision": ["health_care"]}, {"eu-art26-human-oversight"}),
    ({"market": ["eu"], "output": ["emotion"]}, {"eu-art26-human-oversight", "eu-art50-emotion-biometric-notice"}),
    ({"market": ["eu"], "decision": ["sensitive"]}, {"eu-art26-inform-workers"}),
    # A company that built a public chatbot and runs it itself, and a reseller in Texas.
    ({"market": ["california"], "role": ["own"], "people": ["consumers"], "output": ["text", "media"]},
     {"us-ca-ab2013-training-data", "us-ca-sb942-detection-tool", "us-ca-sb942-latent-disclosure"}),
    ({"market": ["texas"], "role": ["distribute"]}, {"us-tx-prohibited-intent"}),
    # A company that had its own tool built is its provider in the EU.
    ({"market": ["eu"], "role": ["own"]}, {"eu-art50-tell-people-it-is-ai", "eu-art4-ai-literacy"}),
])
def test_a_company_that_a_rule_binds_is_never_told_that_it_does_not(answers, expected):
    assert expected <= company(**answers)


@pytest.mark.parametrize("answers,absent", [
    # An internal tool is not marketed, and a system that only scores is not generative AI.
    ({"market": ["colorado"], "role": ["own"], "decision": ["employment"], "weight": ["replaces"]}, "us-co-developer-documentation"),
    ({"market": ["california"], "role": ["offer"], "people": ["consumers"], "output": ["scores"]}, "us-ca-ab2013-training-data"),
    ({"market": ["other"], "role": ["distribute"], "decision": ["employment"]}, "eu-art24-distributor-checks"),
])
def test_a_rule_does_not_reach_further_than_its_trigger(answers, absent):
    assert absent not in company(**answers)


def test_the_command_prints_a_page_for_one_company(capsys):
    assert fr.main([str(fr.FOLDER / "profiles" / "fictional-hr-saas.json")]) == 0
    page = capsys.readouterr().out
    assert page.startswith("# Fictional HR software company: the rules that may reach it\n")
    assert fr.LEGAL in page and "## It reaches the company (" in page and "## It depends on an answer (" in page
    assert "Which of these describe the company or the product?" in page and fr.ALTERNATIVES in page


def test_each_entry_is_printed_under_its_own_heading(capsys):
    fr.main([str(fr.FOLDER / "profiles" / "fictional-manufacturer.json")])
    reached, others = capsys.readouterr().out.split("## It does not reach the company")
    assert "Texas TRAIGA" in reached and "Colorado SB 26-189" not in reached
    assert "Colorado SB 26-189" in others and "It depends on an answer" not in reached


def test_the_command_needs_a_file_or_an_action():
    with pytest.raises(SystemExit):
        fr.main([])


def test_the_command_refuses_a_wrong_file_and_reports_one_that_is_not_json(tmp_path, capsys):
    path = tmp_path / "answers.json"
    path.write_text(json.dumps(answers(market=["mars"])), encoding="utf-8")
    assert fr.main([str(path)]) == 1
    path.write_text("{", encoding="utf-8")
    assert fr.main([str(path)]) == 1
    assert "not valid JSON" in capsys.readouterr().out


def test_the_page_of_questions_and_the_real_rules_are_up_to_date(tmp_path, capsys):
    assert fr.main(["--check"]) == 0
    old = tmp_path / "questionnaire.md"
    old.write_text("old", encoding="utf-8")
    assert fr.main(["--check", "--page", str(old)]) == 1
    assert "out of date" in capsys.readouterr().out
    assert fr.main(["--write", "--page", str(old)]) == 0
    assert fr.main(["--check", "--page", str(old)]) == 0


def test_a_wrong_rule_stops_every_command(monkeypatch, capsys):
    monkeypatch.setattr(fr, "RULES", {"groups": {}, "entries": {}})
    assert fr.main(["--check"]) == 1
    assert "eu-art4-ai-literacy: no rule" in capsys.readouterr().out
