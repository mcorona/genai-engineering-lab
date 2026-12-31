"""The privacy drafts must be reproducible and prove every file or primary source they claim."""
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

WEEK = Path(__file__).absolute().parents[1]


def test_privacy_data_exists():
    assert (WEEK / "privacy/privacy.json").is_file(), "missing privacy data"


@pytest.fixture
def privacy(monkeypatch):
    monkeypatch.syspath_prepend(str(WEEK / "toolkit"))
    return importlib.import_module("build_privacy")


@pytest.fixture
def records(privacy):
    return privacy.load(privacy.FILE), privacy.load_sources(privacy.SOURCES)


def test_all_drafts_are_reproducible_and_marked_draft(privacy, capsys):
    assert privacy.main([]) == 0, capsys.readouterr().out
    capsys.readouterr()
    data = privacy.load(privacy.FILE)
    pages = privacy.render(data, privacy.load_sources(privacy.SOURCES))
    assert set(pages) == set(privacy.PAGES)
    for name, text in pages.items():
        assert text == privacy.PAGES[name].read_text(encoding="utf-8")
        assert "DRAFT" in text and "Not legal advice" in text
    assert privacy.main(["--print", "record_of_processing"]) == 0
    assert capsys.readouterr().out == pages["record_of_processing"]


def test_required_deliverables_exist(privacy):
    expected = {"privacy", "record_of_processing", "dpia_screening", "retention", "privacy_notice"}
    assert set(privacy.PAGES) == expected
    for path in privacy.PAGES.values():
        assert path.is_file(), path.name


@pytest.mark.parametrize("section,field", [
    ("roles", "evidence"), ("roles", "sources"), ("data_map", "evidence"),
    ("processing_activities", "evidence"), ("transfers", "sources"), ("ccpa", "evidence"),
    ("dpia", "sources"), ("gaps", "evidence"), ("notice", "sources"),
])
def test_rejects_missing_file_or_source(privacy, records, section, field):
    data, refs = records
    data[section][0][field] = []
    assert privacy.defects(data, refs)


def changed(privacy, records, edit):
    data, refs = records
    edit(data)
    return privacy.defects(data, refs)


def test_rejects_nonexistent_file(privacy, records):
    found = changed(privacy, records, lambda d: d["roles"][0].update(evidence=["semana-27/does-not-exist.md"]))
    assert any("file" in item for item in found)


def test_rejects_unknown_source(privacy, records):
    found = changed(privacy, records, lambda d: d["roles"][0].update(sources=["not-a-source"]))
    assert any("source" in item for item in found)


@pytest.mark.parametrize("bad", [
    "file:///private/link", "../outside.md", "/etc/passwd", "semana-27/privacy",
])
def test_rejects_links_outside_repository_or_not_files(privacy, records, bad):
    data, refs = records
    data["processing_activities"][0]["evidence"] = [bad]
    assert privacy.defects(data, refs)


@pytest.mark.parametrize("bad", ["<script>alert(1)</script>", "[x](https://evil.invalid)", "a | b",
                                  "# bad", "`code`"])
def test_rejects_markdown_or_html_in_any_claim(privacy, records, bad):
    data, refs = records
    data["roles"][0]["why"] = bad
    assert privacy.defects(data, refs)


def test_rejects_unsafe_title(privacy, records):
    found = changed(privacy, records, lambda d: d.update(title="<script>"))
    assert any("title" in item for item in found)


def test_rejects_missing_or_extra_fields(privacy, records):
    data, refs = records
    del data["roles"][0]["role"]
    data["roles"][1]["unexpected"] = "claim"
    assert len(privacy.defects(data, refs)) >= 2


@pytest.mark.parametrize("edit", [
    lambda d: d["roles"][0].update(role=""),
    lambda d: d["roles"][0].update(evidence=["semana-27/results/privacy.md"] * 2),
    lambda d: d["roles"][0].update(evidence=[""]),
    lambda d: d["roles"][0].update(sources=["gdpr", "gdpr"]),
    lambda d: d["roles"][0].update(sources=[""]),
    lambda d: d.update(title=""),
    lambda d: d.update(disclaimer=""),
    lambda d: d.update(roles=[]),
    lambda d: d.update(unexpected={}),
])
def test_schema_limits_duplicates_and_extra_sections(privacy, records, edit):
    found = changed(privacy, records, edit)
    assert any("schema error" in item for item in found)


def test_rejects_duplicate_ids(privacy, records):
    found = changed(privacy, records, lambda d: d["ccpa"][1].update(topic=d["ccpa"][0]["topic"]))
    assert any("duplicate" in item for item in found)


@pytest.mark.parametrize("registry", [
    {"gdpr": []},
    {"gdpr": {"title": "t", "url": "https://publications.europa.eu/x", "read_on": "2026-12-30", "extra": 1}},
    {"gdpr": {"title": 5, "url": "https://publications.europa.eu/x", "read_on": "2026-12-30"}},
    {"gdpr": {"title": "<bad>", "url": "https://publications.europa.eu/x", "read_on": "2026-12-30"}},
    {"gdpr": {"title": "ok", "url": 5, "read_on": "2026-12-30"}},
    {"gdpr": {"title": "ok", "url": "http://publications.europa.eu/x", "read_on": "2026-12-30"}},
    {"gdpr": {"title": "ok", "url": "https://evil.invalid/x", "read_on": "2026-12-30"}},
    {"gdpr": {"title": "ok", "url": "https://publications.europa.eu.evil.invalid/x", "read_on": "2026-12-30"}},
    {"gdpr": {"title": "ok", "url": "https://cloud.google.com/terms/data-processing-addendum", "read_on": "2026-12-30"}},
    {"gdpr": {"title": "ok", "url": "https://publications.europa.eu/x", "read_on": 5}},
    {"gdpr": {"title": "ok", "url": "https://publications.europa.eu/x", "read_on": "2026-02-30"}},
    {"not-a-source": {"title": "ok", "url": "https://publications.europa.eu/x", "read_on": "2026-12-30"}},
])
def test_rejects_malformed_wrong_publisher_or_unknown_source_records(privacy, tmp_path, registry):
    broken = tmp_path / "broken.json"
    broken.write_text(json.dumps(registry), encoding="utf-8")
    with pytest.raises(ValueError):
        privacy.load_sources(broken)


def test_rejects_empty_source_registry(privacy, tmp_path):
    empty = tmp_path / "empty.json"
    empty.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        privacy.load_sources(empty)


def test_cli_reports_defects_without_publishing(privacy, records, tmp_path, monkeypatch, capsys):
    data, _ = records
    data["roles"][0]["sources"] = ["not-a-source"]
    bad = tmp_path / "defects.json"
    bad.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(privacy, "FILE", bad)
    assert privacy.main(["--print", "privacy"]) == 1
    assert "source" in capsys.readouterr().out


def test_cli_runs_in_an_isolated_interpreter(tmp_path):
    script = WEEK / "toolkit/build_privacy.py"
    result = subprocess.run([sys.executable, "-I", "-B", str(script), "--print", "privacy"],
                            cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert result.stdout == (WEEK / "results/privacy.md").read_text(encoding="utf-8")


def test_rejects_stale_or_missing_page_without_rewriting(privacy, tmp_path, monkeypatch, capsys):
    page = tmp_path / "privacy.md"
    page.write_text("stale", encoding="utf-8")
    monkeypatch.setattr(privacy, "PAGES", {**privacy.PAGES, "privacy": page})
    assert privacy.main([]) == 1
    assert "--print" in capsys.readouterr().out
    assert page.read_text(encoding="utf-8") == "stale"


def test_invalid_json_does_not_leak_marker(privacy, tmp_path, monkeypatch, capsys):
    bad = tmp_path / "private-marker.json"
    bad.write_text('{"private-marker": 1, "private-marker": 2}', encoding="utf-8")
    monkeypatch.setattr(privacy, "FILE", bad)
    assert privacy.main(["--print", "privacy"]) == 1
    output = capsys.readouterr()
    assert "private-marker" not in output.out + output.err


def test_every_legal_source_has_link_and_reading_date(privacy, records):
    data, refs = records
    pages = privacy.render(data, refs)
    keys = {key for row in data["roles"] + data["transfers"] for key in row["sources"]}
    for key in keys:
        ref = refs[key]
        assert f"]({ref['url']}) (read {ref['read_on']})" in pages["privacy"]
        assert ref["url"].startswith("https://")


def test_aws_transfer_row_names_the_mechanism_and_keeps_the_signed_terms_open(privacy, records):
    page = privacy.render(*records)["privacy"]
    row = next(line for line in page.splitlines() if line.startswith("| AWS production hosting and Bedrock |"))
    assert "Standard Contractual Clauses" in row and "12.2" in row
    assert "ask in the contract" in row


def test_notice_keeps_unconfirmed_sale_and_contracts_conditional(privacy, records):
    data, refs = records
    page = privacy.render(data, refs)["privacy_notice"]
    assert "We do not sell your data" not in page
    assert "client must confirm its practice" in page
    assert "only if the client has signed the required contracts" in page
    assert "process the data under contract" not in page
