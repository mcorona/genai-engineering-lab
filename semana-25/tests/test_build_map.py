"""The one-page map: every date comes from the register, nothing verified is left out, and it prints on one page."""
import hashlib
import json

import build_map as bm
import pytest

OPEN = {"id": "us-open", "status": "in_force", "effective_date": "2026-01-01", "challenged": False, "verified": True, "read_on": "2026-12-28"}
LATER = OPEN | {"id": "us-later", "status": "scheduled", "effective_date": "2027-12-02", "read_on": "2026-12-20"}
FREE = OPEN | {"id": "nist-free", "status": "voluntary", "effective_date": None}
DOUBT = OPEN | {"id": "us-doubt", "verified": False}
ENTRIES = {entry["id"]: entry for entry in (OPEN, LATER, FREE, DOUBT)}
PDF = b"%PDF-1.4\n/Type /Pages /Count 1\n/Type /Page\n/MediaBox [0 0 792 612]\n%%EOF"


def the_map(**changes):
    return {
        "title": "Rules", "columns": ["Use", "Offer"],
        "rows": [{"name": "Laws", "cells": [[{"text": "Do this", "entries": ["us-open"]}, {"text": "Do that", "entries": ["us-later"]}],
                                            [{"text": "Try it", "entries": ["nist-free"]}]]}],
        "timeline": {"2027-12-02": "That starts"}, "now": ["One", "Two", "Three"],
    } | changes


def cell(*items):
    return the_map(rows=[{"name": "Laws", "cells": [list(items), []]}])


ALL = {"text": "All", "entries": ["us-later"]}, {"text": "Free", "entries": ["nist-free"]}


def test_a_map_that_agrees_with_the_register_passes():
    assert bm.defects(the_map(), ENTRIES) == []


@pytest.mark.parametrize("item,reason", [
    ({"text": "Mix", "entries": ["us-open", "us-later"]}, "Mix: its entries do not share one date and status"),
    ({"text": "Ghost", "entries": ["us-open", "us-ghost"]}, "Ghost: not in the register: us-ghost"),
    ({"text": "Doubt", "entries": ["us-open", "us-doubt"]}, "Doubt: unverified entries do not reach the map: us-doubt"),
    ({"text": "a | b", "entries": ["us-open"]}, f"a | b: {bm.UNSAFE}"),
])
def test_an_item_that_disagrees_with_the_register_is_refused(item, reason):
    assert reason in bm.defects(cell(item, *ALL), ENTRIES)


def test_an_item_cites_at_least_one_entry():
    assert "Empty: it cites no entry" in bm.defects(cell({"text": "Empty", "entries": []}, {"text": "x", "entries": ["us-open"]}, *ALL), ENTRIES)


def test_a_verified_entry_left_out_is_named():
    assert bm.defects(cell(*ALL), ENTRIES) == ["us-open: verified, but not on the map"]


@pytest.mark.parametrize("changes,reason", [
    ({"timeline": {}}, "timeline: no line for 2027-12-02"),
    ({"timeline": {"2027-12-02": "x", "2030-01-01": "y"}}, "timeline: nothing in the register starts on 2030-01-01"),
    ({"now": ["One", "Two"]}, "the map needs three lines on what to do now"),
    ({"now": ["One", "Two", "<b>"]}, f"<b>: {bm.UNSAFE}"),
    ({"timeline": {"2027-12-02": "<b>"}}, f"<b>: {bm.UNSAFE}"),
    ({"title": "<b>"}, f"<b>: {bm.UNSAFE}"),
    ({"columns": ["Use"]}, "Laws: it needs one cell per column"),
])
def test_the_rest_of_the_page_is_checked_too(changes, reason):
    assert reason in bm.defects(the_map(**changes), ENTRIES)


def test_a_date_that_has_started_keeps_its_line():
    started = ENTRIES | {"us-later": LATER | {"status": "in_force"}}
    assert bm.defects(the_map(), started) == []


@pytest.mark.parametrize("changes,when", [
    ({}, "since Jan 1, 2026"),
    ({"status": "scheduled", "effective_date": "2027-12-02"}, "from Dec 2, 2027"),
    ({"status": "voluntary", "effective_date": None}, "voluntary"),
    ({"challenged": True}, "since Jan 1, 2026, challenged"),
])
def test_the_date_of_an_item_is_the_registers(changes, when):
    assert bm.when(OPEN | changes) == when


def test_both_pages_say_the_same():
    markdown, page = bm.markdown(the_map(), ENTRIES), bm.html_page(the_map(), ENTRIES)
    for text in ("Rules", "Do this", "since Jan 1, 2026", "from Dec 2, 2027", "voluntary", "Dec 2, 2027", "That starts", "One", "Three",
                 "Not legal advice", "Dec 20, 2026"):
        assert text in markdown and text in page


def test_the_page_escapes_its_text():
    assert "Staff&#x27;s &amp; more" in bm.html_page(the_map(title="Staff's & more"), ENTRIES)


@pytest.mark.parametrize("pdf,reason", [
    (PDF, None),
    (PDF.replace(b"/Type /Page\n", b"/Type /Page\n/Type /Page\n"), "it has 2 pages, not one"),
    (PDF.replace(b"792 612", b"842 595"), "it is not Letter size"),
])
def test_the_printed_map_is_one_letter_page(pdf, reason):
    assert bm.pdf_defect(pdf) == reason


def test_the_pdf_must_come_from_the_current_page(tmp_path):
    for name in bm.OUTPUTS:
        (tmp_path / name).write_bytes(PDF)
    bm.seal(tmp_path)
    assert bm.printed_defects(tmp_path) == []
    (tmp_path / "regulatory_map.pdf").write_bytes(PDF.replace(b"792 612", b"842 595"))
    bm.seal(tmp_path)
    assert bm.printed_defects(tmp_path) == ["regulatory_map.pdf: it is not Letter size"]
    (tmp_path / "regulatory_map.html").write_text("changed", encoding="utf-8")
    assert bm.printed_defects(tmp_path) == ["regulatory_map.pdf was printed from another version: run again with --print"]


def test_the_command_writes_checks_and_prints(tmp_path, monkeypatch, capsys):
    (tmp_path / "map.json").write_text((bm.FOLDER / "map.json").read_text(encoding="utf-8"), encoding="utf-8")
    calls = []

    def chrome(command, **options):
        calls.append((command, options))
        (tmp_path / "regulatory_map.pdf").write_bytes(PDF)

    monkeypatch.setattr(bm.subprocess, "run", chrome)
    assert bm.main(["--folder", str(tmp_path)]) == 1
    assert "regulatory_map.md is out of date" in capsys.readouterr().out
    assert bm.main(["--folder", str(tmp_path), "--print"]) == 0
    assert bm.main(["--folder", str(tmp_path)]) == 0
    (command, options), = calls
    assert command[0] == bm.CHROME and options == {"check": True, "capture_output": True, "timeout": 60}
    assert (tmp_path / "regulatory_map.sha256").read_text(encoding="utf-8").splitlines()[1] == (
        hashlib.sha256(PDF).hexdigest() + "  regulatory_map.pdf")


def test_a_wrong_map_is_not_written(tmp_path, capsys):
    (tmp_path / "map.json").write_text(json.dumps(the_map()), encoding="utf-8")
    assert bm.main(["--folder", str(tmp_path), "--print"]) == 1
    assert "not in the register" in capsys.readouterr().out and not (tmp_path / "regulatory_map.md").exists()


def test_the_real_map_is_up_to_date():
    assert bm.main([]) == 0
