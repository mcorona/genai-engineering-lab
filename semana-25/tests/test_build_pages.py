"""Each results page shows the register and the assessment exactly, and an out-of-date page fails the check."""
import json

import build_pages as bp
import pytest

ENTRY = {
    "id": "us-example-notice", "regime": "Example Act", "section": "Section 1", "roles": ["deployer", "gpai_provider"],
    "trigger": "Uses an AI system", "obligation": "Tell people.", "status": "scheduled", "challenged": False,
    "effective_date": "2027-02-01", "source_url": "https://example.gov/act", "verified": True, "read_on": "2027-01-01",
    "review_by": "2027-02-01",
}
APPLIES = {"verdict": "applies", "reason": "It answers people.", "coverage": "partial",
           "evidence": [{"path": "README.md", "shows": "The first proof."}, {"path": "LICENSE", "shows": "The second."}],
           "missing": "A notice.", "next": "week 26"}
RULE = "[Example Act, Section 1](https://example.gov/act)"
PAGE = f"# Title\n\nBefore.\n\n{bp.START}\n{bp.END}\n\nAfter.\n"


def system(entry=APPLIES):
    return {"name": "Example", "assessed_on": "2027-01-01", "entries": {ENTRY["id"]: entry}}


def week(tmp_path, entry=ENTRY, assessed=None):
    for folder in ("register", "results", "systems"):
        (tmp_path / folder).mkdir()
    for regime in bp.PAGES:
        entries = [entry] if regime == "us" else []
        (tmp_path / "register" / f"{regime}.json").write_text(json.dumps(entries), encoding="utf-8")
    (tmp_path / "systems" / "legacybridge.json").write_text(json.dumps(assessed or system()), encoding="utf-8")
    for name in (*bp.PAGES.values(), bp.CLASSIFICATION, bp.CROSSWALK):
        (tmp_path / "results" / name).write_text(PAGE, encoding="utf-8")
    return tmp_path


def row(**changes):
    return bp.table([ENTRY | changes]).splitlines()[2]


def test_a_row_has_the_duty_who_owes_it_and_its_date():
    assert row() == (f"| {RULE} | deployer, GPAI provider | Uses an AI system | Tell people. | Scheduled: 2027-02-01 |")


@pytest.mark.parametrize("changes,cell", [
    ({"status": "in_force", "effective_date": "2026-01-01"}, "In force since 2026-01-01"),
    ({"status": "voluntary", "effective_date": None}, "Voluntary"),
    ({"status": "proposed", "effective_date": None}, "Proposed"),
    ({"status": "proposed", "effective_date": "2028-01-01"}, "Proposed: 2028-01-01"),
    ({"challenged": True}, "Scheduled: 2027-02-01, challenged"),
    ({"verified": False}, "Scheduled: 2027-02-01, **unverified**"),
])
def test_the_date_cell_says_what_is_not_settled(changes, cell):
    assert row(**changes).endswith(f"| {cell} |")


@pytest.mark.parametrize("verdict,title", [("applies", "Applies today"), ("conditional", "Would apply if the use changed"),
                                           ("does_not_apply", "Does not apply")])
def test_the_classification_groups_the_entries_by_verdict(verdict, title):
    entry = APPLIES if verdict == "applies" else {"verdict": verdict, "reason": "It answers people."}
    assert bp.classification({"us": [ENTRY]}, system(entry)) == (
        f"### {title} (1)\n\n| Rule | Why | What it asks | Status |\n|---|---|---|---|\n"
        f"| {RULE} | It answers people. | Tell people. | Scheduled: 2027-02-01 |")


def test_the_nist_risks_are_listed_from_the_highest_level_to_the_lowest():
    risks = {"nist-genai-a": ("low", "low"), "nist-genai-b": ("medium", "high"), "nist-genai-c": ("medium", "medium")}
    entries = [ENTRY | {"id": name, "trigger": f"Risk {name[-1]}: what it is"} for name in risks]
    data = system() | {"entries": {name: APPLIES | {"risk": {"likelihood": likely, "impact": impact, "why": f"Why {name[-1]}."}}
                                   for name, (likely, impact) in risks.items()}}
    page = bp.classification({"nist": entries}, data)
    assert page.endswith(
        "### The twelve NIST risks, by level\n\n| Risk | Level | Likelihood | Impact | Why |\n|---|---|---|---|---|\n"
        "| [Risk b](https://example.gov/act) | **high** | medium | high | Why b. |\n"
        "| [Risk c](https://example.gov/act) | medium | medium | medium | Why c. |\n"
        "| [Risk a](https://example.gov/act) | low | low | low | Why a. |")


def test_the_crosswalk_links_each_proof_and_names_what_is_missing():
    assert bp.crosswalk({"eu": [], "us": [ENTRY]}, system()) == (
        "### U.S. laws: 0 covered, 1 partial, 0 gaps\n\n"
        "| Rule | What it asks | Coverage | Evidence | Missing | Next |\n|---|---|---|---|---|---|\n"
        f"| {RULE} | Tell people. | partial | [README.md](../../README.md): The first proof.<br>[LICENSE](../../LICENSE): The second. "
        "| A notice. | week 26 |")


def test_a_gap_stands_out_and_a_covered_duty_has_no_next_step():
    gap = bp.crosswalk({"eu": [ENTRY]}, system(APPLIES | {"coverage": "gap", "evidence": []}))
    assert gap.startswith("### EU AI Act: 0 covered, 0 partial, 1 gap\n") and "| **gap** | – | A notice. | week 26 |" in gap
    covered = bp.crosswalk({"nist": [ENTRY]}, system(APPLIES | {"coverage": "covered", "missing": "", "next": "none"}))
    assert covered.startswith("### NIST: 1 covered, 0 partial, 0 gaps\n") and covered.endswith(" | – | – |")


@pytest.mark.parametrize("verdict", ["conditional", "does_not_apply"])
def test_the_crosswalk_holds_only_what_applies(verdict):
    assert bp.crosswalk({"us": [ENTRY]}, system({"verdict": verdict, "reason": "No."})) == ""


def test_only_the_text_between_the_markers_changes():
    once = bp.fill(PAGE, "TABLE")
    assert once == f"# Title\n\nBefore.\n\n{bp.START}\n\nTABLE\n\n{bp.END}\n\nAfter.\n"
    assert bp.fill(once, "TABLE") == once


@pytest.mark.parametrize("page", ["no markers", bp.START, bp.END, f"{bp.END}\n{bp.START}\n", PAGE + PAGE,
                                  f"{bp.START}\n{PAGE}", f"{PAGE}{bp.END}\n"])
def test_a_page_without_one_pair_of_markers_is_refused(page):
    with pytest.raises(ValueError, match="one pair of markers"):
        bp.fill(page, "TABLE")


def test_the_check_fails_until_the_pages_are_written(tmp_path, capsys):
    folder = week(tmp_path)
    assert bp.main(["--week", str(folder)]) == 1
    printed = capsys.readouterr().out
    assert all(f"{name} is out of date" in printed for name in (*bp.PAGES.values(), bp.CLASSIFICATION, bp.CROSSWALK))
    assert bp.main(["--week", str(folder), "--write"]) == 0
    assert bp.main(["--week", str(folder)]) == 0
    assert "Tell people." in (folder / "results" / "us_laws.md").read_text(encoding="utf-8")
    assert "A notice." in (folder / "results" / bp.CROSSWALK).read_text(encoding="utf-8")


@pytest.mark.parametrize("changes", [
    {"entry": ENTRY | {"obligation": "<script>"}},
    {"assessed": system(APPLIES | {"reason": "<script>"})},
])
def test_unsafe_data_never_reaches_a_page(tmp_path, capsys, changes):
    folder = week(tmp_path, **changes)
    assert bp.main(["--week", str(folder), "--write"]) == 1
    assert (folder / "results" / "us_laws.md").read_text(encoding="utf-8") == PAGE
    assert "us-example-notice" in capsys.readouterr().out


def test_the_real_pages_are_up_to_date():
    assert bp.main([]) == 0
