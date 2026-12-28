"""Each results page shows its register's entries exactly, and an out-of-date page fails the check."""
import json

import build_pages as bp
import pytest

ENTRY = {
    "id": "us-example-notice", "regime": "Example Act", "section": "Section 1", "roles": ["deployer", "gpai_provider"],
    "trigger": "Uses an AI system", "obligation": "Tell people.", "status": "scheduled", "challenged": False,
    "effective_date": "2027-02-01", "source_url": "https://example.gov/act", "verified": True, "read_on": "2027-01-01",
    "review_by": "2027-02-01", "coverage": "pending", "evidence": [],
}
PAGE = f"# Title\n\nBefore.\n\n{bp.START}\n{bp.END}\n\nAfter.\n"


def week(tmp_path, entries=(ENTRY,), page=PAGE):
    (tmp_path / "register").mkdir()
    (tmp_path / "results").mkdir()
    for regime, name in bp.PAGES.items():
        (tmp_path / "register" / f"{regime}.json").write_text(json.dumps(list(entries) if regime == "us" else []), encoding="utf-8")
        (tmp_path / "results" / name).write_text(page, encoding="utf-8")
    return tmp_path


def row(**changes):
    return bp.table([ENTRY | changes]).splitlines()[2]


def test_a_row_has_the_duty_who_owes_it_and_its_date():
    assert row() == ("| [Example Act, Section 1](https://example.gov/act) | deployer, GPAI provider | Uses an AI system | Tell people. "
                     "| Scheduled: 2027-02-01 |")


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
    assert "us_laws.md is out of date" in capsys.readouterr().out
    assert bp.main(["--week", str(folder), "--write"]) == 0
    assert bp.main(["--week", str(folder)]) == 0
    assert "Tell people." in (folder / "results" / "us_laws.md").read_text(encoding="utf-8")


def test_an_unsafe_register_never_reaches_a_page(tmp_path, capsys):
    folder = week(tmp_path, [ENTRY | {"obligation": "<script>"}])
    assert bp.main(["--week", str(folder), "--write"]) == 1
    assert (folder / "results" / "us_laws.md").read_text(encoding="utf-8") == PAGE
    assert "us-example-notice" in capsys.readouterr().out


def test_the_real_pages_are_up_to_date():
    assert bp.main([]) == 0
