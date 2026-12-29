"""The impact assessment's page shows the assessment exactly, and an out-of-date page fails the check."""
import json

import build_assessment as ba
import pytest
from test_check_assessment import assessment, harm, treatment

PAGE = f"# Title\n\nBefore.\n\n{ba.START}\n{ba.END}\n\nAfter.\n"


def section(content, title):
    return content.split(f"### {title}\n\n")[1].split("\n\n### ")[0]


def test_the_harms_go_from_the_highest_level_to_the_lowest_with_their_proof():
    harms = [harm(id="a", says="Small.", likelihood="low", impact="low"),
             harm(id="b", says="Big.", source="misuse", register=[]),
             harm(id="c", says="Middle.", source="intended_use", impact="medium")]
    lines = section(ba.content(assessment(harms=harms)), "Harms (3): 1 high, 1 medium, 1 low").splitlines()
    assert lines[0] == "| Who | What could go wrong | Where it comes from | Level | Likelihood | Impact | Why | Rules |"
    assert lines[2] == ("| People who ask | Big. | Misuse | **high** | medium | high | It was seen once. "
                        "([README.md](../../README.md)) | – |")
    assert [line.split(" | ")[1:4] for line in lines[3:]] == [["Middle.", "Intended use", "medium"], ["Small.", "Failure", "low"]]
    assert lines[4].endswith("| nist-genai-confabulation |")


def test_the_treatment_shows_what_is_left_from_the_highest_level_to_the_lowest():
    kept = {"likelihood": "medium", "impact": "high"}
    harms = [harm(id="a", says="Small."), harm(id="b", says="Big.", source="misuse", treatment=treatment(option="share", when="in use", left=kept)),
             harm(id="c", says="Middle.", source="intended_use", treatment=treatment(left={"likelihood": "low", "impact": "medium"}))]
    lines = section(ba.content(assessment(harms=harms)), "Treatment (3): what would be left is 1 high, 1 medium, 1 low").splitlines()
    assert lines[0] == "| What could go wrong | Today | What to do | How | Who | When | What would be left |"
    assert lines[2:] == ["| Big. | **high** | Share | Check the figure. | System owner | In use | **high** |",
                         "| Small. | **high** | Reduce | Check the figure. | System owner | Before first use | medium |",
                         "| Middle. | **high** | Reduce | Check the figure. | System owner | Before first use | low |"]


def test_the_decision_shows_its_status_and_what_it_accepts():
    kept = {"likelihood": "medium", "impact": "high"}
    harms = [harm(says="Big.", treatment=treatment(option="share", left=kept)), *assessment()["harms"][1:]]
    decision = {"status": "proposed", "says": "Do not go ahead yet.", "accepts": ["wrong-figure"]}
    assert section(ba.content(assessment(harms=harms, decision=decision)), "Decision: proposed, not signed") == (
        "Do not go ahead yet.\n\nHarms that would stay high, which whoever signs has to accept by name:\n\n- Big.")


def test_a_signed_decision_shows_who_and_when():
    decision = {"status": "signed", "says": "Go ahead.", "accepts": [], "signed_by": "A Person", "signed_on": "2026-12-28"}
    assert section(ba.content(assessment(decision=decision)), "Decision: signed by A Person on 2026-12-28") == "Go ahead."


def test_a_benefit_says_what_shows_it_and_what_was_not_measured():
    benefits = [{"party": "users", "says": "Fast.", "evidence": ["README.md", "LICENSE"], "missing": "The time saved."},
                {"party": "users", "says": "Clear.", "evidence": ["README.md"]},
                {"party": "users", "says": "Calm.", "evidence": [], "missing": "Everything."}]
    assert section(ba.content(assessment(benefits=benefits)), "Benefits (3)").splitlines()[2:] == [
        "| People who ask | Fast. | [README.md](../../README.md), [LICENSE](../../LICENSE) | The time saved. |",
        "| People who ask | Clear. | [README.md](../../README.md) | – |",
        "| People who ask | Calm. | – | Everything. |"]


def test_the_parties_are_split_into_directly_affected_and_others():
    parties = [{"id": "users", "who": "People who ask", "relation": "direct"}, {"id": "buyers", "who": "Customers", "relation": "other"}]
    page = ba.content(assessment(parties=parties, benefits=[{"party": "buyers", "says": "Good.", "evidence": ["LICENSE"]}]))
    assert section(page, "Who is affected") == "- **Directly:** People who ask.\n- **Others:** Customers."


def test_the_description_follows_the_clauses_and_names_what_is_not_known():
    description = assessment()["description"] | {"6.2": [{"says": "It is a tool.", "evidence": ["README.md"]}, {"missing": "Its owner."}]}
    page = ba.content(assessment(description=description))
    assert page.startswith("**System:** Example. **Assessed on:** 2026-12-28.\n\n### Its scope (6.2)\n\n- It is a tool. ([README.md](../../README.md))\n- **Missing:** Its owner.\n\n### What the system is (6.3.1)\n")


def files(tmp_path, data=None):
    file, page = tmp_path / "example.json", tmp_path / "example.md"
    file.write_text(json.dumps(data or assessment()), encoding="utf-8")
    page.write_text(PAGE, encoding="utf-8")
    return page, ["--file", str(file), "--page", str(page)]


def test_write_fills_the_page_and_the_check_then_passes(tmp_path, capsys):
    page, args = files(tmp_path)
    assert ba.main(args) == 1
    assert capsys.readouterr().out == "example.md is out of date: run again with --write\n"
    assert page.read_text(encoding="utf-8") == PAGE
    assert ba.main([*args, "--write"]) == 0
    text = page.read_text(encoding="utf-8")
    assert text.startswith("# Title\n\nBefore.") and text.endswith("After.\n") and "### Harms (3): 3 high" in text
    assert ba.main(args) == 0
    assert capsys.readouterr().out == "example.md is up to date\n" * 2


def test_a_wrong_assessment_is_never_written(tmp_path, capsys):
    page, args = files(tmp_path, assessment(harms=[harm(says="<b>x</b>"), *assessment()["harms"][1:]]))
    assert ba.main([*args, "--write"]) == 1
    assert page.read_text(encoding="utf-8") == PAGE
    assert "markup" in capsys.readouterr().out


def test_without_a_page_the_result_goes_beside_its_file_and_never_to_legacybridges_page(tmp_path, monkeypatch):
    legacybridge = tmp_path / "impact_assessment.md"
    legacybridge.write_text(PAGE, encoding="utf-8")
    monkeypatch.setattr(ba, "PAGE", legacybridge)
    page, args = files(tmp_path)
    assert ba.main([*args[:2], "--write"]) == 0
    assert "**System:** Example." in page.read_text(encoding="utf-8")
    assert legacybridge.read_text(encoding="utf-8") == PAGE


def test_the_links_work_from_any_folder(tmp_path):
    deep = tmp_path / "one" / "two" / "three"
    deep.mkdir(parents=True)
    page, args = files(deep)
    assert ba.main([*args, "--write"]) == 0
    link = page.read_text(encoding="utf-8").split("[README.md](")[1].split(")")[0]
    assert (deep / link).resolve() == (ba.ROOT / "README.md").resolve()


def test_the_page_of_the_repository_is_up_to_date():
    assert ba.main([]) == 0


@pytest.mark.parametrize("line", ["Not legal advice", "not a certification", "for review by the client's counsel"])
def test_the_page_says_what_it_is_not(line):
    page = (ba.HERE.parent / "results" / "impact_assessment.md").read_text(encoding="utf-8")
    assert line in page.split(ba.START)[0]
