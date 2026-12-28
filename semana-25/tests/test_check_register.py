"""The register refuses an entry without an official source, with inconsistent dates or with unsafe text."""
import json
from datetime import date

import check_register as cr
import pytest

TODAY = date(2027, 1, 10)


def entry(**changes):
    base = {
        "id": "us-example-notice",
        "regime": "Example State AI Act",
        "section": "Section 1",
        "roles": ["deployer"],
        "trigger": "Uses an AI system in the example state",
        "obligation": "Tell people that they are talking to an AI system.",
        "status": "in_force",
        "challenged": False,
        "effective_date": "2026-01-01",
        "source_url": "https://example.gov/act",
        "verified": True,
        "read_on": "2027-01-01",
        "review_by": "2027-06-01",
        "coverage": "pending",
        "evidence": [],
    }
    return base | changes


def register(tmp_path, entries, name="us"):
    folder = tmp_path / "register"
    folder.mkdir(exist_ok=True)
    for regime in cr.REGIMES:
        (folder / f"{regime}.json").write_text(json.dumps(entries if regime == name else []), encoding="utf-8")
    return folder


def defects(tmp_path, *entries, name="us"):
    return cr.defects(register(tmp_path, list(entries), name), tmp_path)


def test_a_complete_entry_passes(tmp_path):
    assert defects(tmp_path, entry()) == []


@pytest.mark.parametrize("field", sorted(entry()))
def test_every_field_is_required(tmp_path, field):
    incomplete = entry()
    del incomplete[field]
    assert len(defects(tmp_path, incomplete)) >= 1


@pytest.mark.parametrize("changes", [
    {"extra": 1},
    {"roles": []},
    {"roles": ["lawyer"]},
    {"roles": ["deployer", "deployer"]},
    {"status": "maybe"},
    {"coverage": "yes"},
    {"verified": "yes"},
    {"read_on": "2027-13-01"},
    {"read_on": "20270101"},
    {"id": "US Example"},
    {"obligation": ""},
    {"obligation": "   "},
    {"obligation": "x" * 401},
])
def test_a_value_outside_the_schema_is_refused(tmp_path, changes):
    assert defects(tmp_path, entry(**changes))


@pytest.mark.parametrize("text", ["<script>alert(1)</script>", "a | b", "[link](https://example.com)", "two\nlines", "ends\n",
                                  "right-to-left \u202e override", "zero\u200bwidth", "filler\u3164", "joiner\u034f", "variation\ufe0f",
                                  "supplement\U000e0100", "l\u0430w with a Cyrillic letter", "see https://evil.example/login",
                                  "see WWW.evil.example", "write to a@evil.example", "`code`", "ends with \\",
                                  "http:&#47;&#47;evil.example"])
@pytest.mark.parametrize("field", ["regime", "section", "trigger", "obligation"])
def test_markup_and_invisible_text_never_reach_a_page(tmp_path, field, text):
    assert defects(tmp_path, entry(**{field: text}))


@pytest.mark.parametrize("url", [
    "http://example.gov/act",
    "javascript:alert(1)",
    "https://example.gov@evil.example/act",
    "https://example.gov:8443/act",
    "https://example.gov/a b",
    "https://example.gov/act\n",
    "https://example.gov/a)[x](https://evil.example",
    "https://example.gov\\@evil.example/",
])
def test_an_unsafe_link_is_refused_even_when_unverified(tmp_path, url):
    assert defects(tmp_path, entry(source_url=url, verified=False))


@pytest.mark.parametrize("url", ["https://lawfirm.example/alert", "https://fakegov/act", "https://example.gov.evil.example/act",
                                 "https://noteuropa.eu/act"])
def test_only_an_official_source_verifies_an_entry(tmp_path, url):
    assert defects(tmp_path, entry(source_url=url)) == ["us-example-notice: verified needs an official source"]
    assert defects(tmp_path, entry(source_url=url, verified=False)) == []


@pytest.mark.parametrize("url", ["https://eur-lex.europa.eu/eli/reg/2024/1689/oj", "https://leg.example.gov/bills/1"])
def test_official_sources_are_the_european_union_and_us_governments(tmp_path, url):
    assert defects(tmp_path, entry(source_url=url)) == []


@pytest.mark.parametrize("changes,reason", [
    ({"effective_date": "2027-01-02"}, "in force, but its date is after the day it was read"),
    ({"effective_date": None}, "in_force needs an effective date"),
    ({"status": "scheduled", "effective_date": None, "review_by": "2027-03-01"}, "scheduled needs an effective date"),
    ({"status": "scheduled", "effective_date": "2027-01-01", "review_by": "2027-03-01"},
     "scheduled, but its date is not after the day it was read"),
    ({"status": "voluntary"}, "voluntary has no effective date"),
])
def test_the_status_agrees_with_the_effective_date(tmp_path, changes, reason):
    assert defects(tmp_path, entry(**changes)) == [f"us-example-notice: {reason}"]


@pytest.mark.parametrize("changes", [
    {"effective_date": "2027-01-01"},
    {"status": "scheduled", "effective_date": "2027-01-02", "review_by": "2027-03-01"},
    {"status": "voluntary", "effective_date": None},
    {"status": "proposed", "effective_date": None, "review_by": "2027-03-01"},
])
def test_the_dates_each_status_accepts(tmp_path, changes):
    assert defects(tmp_path, entry(**changes)) == []


@pytest.mark.parametrize("changes,days", [
    ({}, 180),
    ({"status": "scheduled", "effective_date": "2028-01-01"}, 90),
    ({"status": "proposed", "effective_date": None}, 90),
    ({"challenged": True}, 90),
])
def test_what_may_move_is_reviewed_sooner(tmp_path, changes, days):
    read = date(2027, 1, 1)
    last = date.fromordinal(read.toordinal() + days).isoformat()
    late = date.fromordinal(read.toordinal() + days + 1).isoformat()
    assert defects(tmp_path, entry(**changes, review_by=last)) == []
    assert defects(tmp_path, entry(**changes, review_by=late)) == [
        f"us-example-notice: the review must come 1 to {days} days after the reading"]


def test_the_review_comes_after_the_reading(tmp_path):
    assert defects(tmp_path, entry(review_by="2027-01-02")) == []
    assert defects(tmp_path, entry(review_by="2027-01-01")) == [
        "us-example-notice: the review must come 1 to 180 days after the reading"]


def test_covered_needs_evidence_and_a_gap_has_none(tmp_path):
    (tmp_path / "proof.md").write_text("x", encoding="utf-8")
    for coverage in ("covered", "partial"):
        assert defects(tmp_path, entry(coverage=coverage)) == [f"us-example-notice: {coverage} needs evidence"]
        assert defects(tmp_path, entry(coverage=coverage, evidence=["proof.md"])) == []
    for coverage in ("gap", "pending", "not_applicable"):
        assert defects(tmp_path, entry(coverage=coverage, evidence=["proof.md"])) == [
            f"us-example-notice: {coverage} has no evidence"]


@pytest.mark.parametrize("path", ["missing.md", "register", "../outside.md", "/etc/hosts"])
def test_evidence_is_a_file_of_the_repository(tmp_path, path):
    root = tmp_path / "root"
    root.mkdir()
    (tmp_path / "outside.md").write_text("x", encoding="utf-8")
    folder = register(root, [entry(coverage="covered", evidence=[path])])
    assert cr.defects(folder, root) == [f"us-example-notice: not a file of the repository: {path}"]


@pytest.mark.parametrize("name", ["a](x)<img src=x>.md", "zero\u200bwidth.md", "two\nlines.md"])
def test_an_evidence_path_carries_no_markup_even_when_the_file_exists(tmp_path, name):
    (tmp_path / name).write_text("x", encoding="utf-8")
    assert defects(tmp_path, entry(coverage="covered", evidence=[name])) == [
        "us-example-notice: empty text, markup, a link or a character outside plain English"]


def test_every_allowed_character_is_accepted(tmp_path):
    assert defects(tmp_path, entry(obligation="".join(sorted(cr.PLAIN)))) == []
    assert defects(tmp_path, entry(section="Bus. & Com. Code \u00a7552.105(e)(2)(D)")) == []


def test_an_id_is_unique_and_names_its_file(tmp_path):
    assert defects(tmp_path, entry(), entry()) == ["us-example-notice: repeated id"]
    assert defects(tmp_path, entry(), name="eu") == ["us-example-notice: the id does not start with eu-"]


def test_a_file_that_is_not_a_list_is_refused(tmp_path):
    folder = register(tmp_path, [])
    (folder / "eu.json").write_text("{}", encoding="utf-8")
    assert cr.defects(folder, tmp_path) == ["eu.json: it is not a list of entries"]


@pytest.mark.parametrize("changes,today,expected", [
    ({}, date(2027, 6, 1), []),
    ({}, date(2027, 6, 2), ["us-example-notice: its review was due on 2027-06-01"]),
    ({}, date(2027, 1, 1), []),
    ({}, date(2026, 12, 31), ["us-example-notice: read on a future date, 2027-01-01"]),
    ({"status": "scheduled", "effective_date": "2027-02-01", "review_by": "2027-03-01"}, date(2027, 1, 31), []),
    ({"status": "scheduled", "effective_date": "2027-02-01", "review_by": "2027-03-01"}, date(2027, 2, 1),
     ["us-example-notice: scheduled, but it applies since 2027-02-01"]),
])
def test_freshness_depends_on_the_day(changes, today, expected):
    assert cr.stale([entry(**changes)], today) == expected


def test_the_command_fails_on_a_defect_and_on_a_stale_entry(tmp_path, capsys):
    folder = str(register(tmp_path, [entry()]))
    assert cr.main(["--folder", folder], TODAY) == 0
    assert "1 entry checked" in capsys.readouterr().out
    assert cr.main(["--folder", folder, "--fresh"], TODAY) == 0
    assert cr.main(["--folder", folder], date(2028, 1, 1)) == 0
    assert cr.main(["--folder", folder, "--fresh"], date(2028, 1, 1)) == 1
    assert "its review was due" in capsys.readouterr().out
    assert cr.main(["--folder", str(register(tmp_path, [entry(status="maybe")])), "--fresh"], TODAY) == 1


def test_the_real_register_passes():
    assert cr.defects(cr.HERE, cr.ROOT) == []
