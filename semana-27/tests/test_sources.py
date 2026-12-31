"""A link is not a reading. Check the record, its provenance and the published list."""
import importlib
import subprocess
import sys
from pathlib import Path

import pytest

WEEK = Path(__file__).absolute().parents[1]


def test_inventory_exists():
    assert (WEEK / "sources.json").is_file(), "missing primary reading records"


@pytest.fixture
def sources(monkeypatch):
    monkeypatch.syspath_prepend(str(WEEK / "toolkit"))
    return importlib.import_module("build_sources")


def test_inventory_matches_page_and_covers_plan(sources, capsys):
    assert sources.main(["--print"]) == 0
    text = capsys.readouterr().out
    assert text == sources.PAGE.read_text(encoding="utf-8")
    assert "Not legal advice" in text
    assert sources.main([]) == 0, capsys.readouterr().out


def test_cli_runs_in_an_isolated_interpreter(tmp_path):
    script = WEEK / "toolkit/build_sources.py"
    result = subprocess.run([sys.executable, "-I", "-B", str(script), "--print"], cwd=tmp_path,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode in (0, 1), result.stderr
    assert result.stderr == ""
    assert "# Week 27 primary sources" in result.stdout


def test_missing_reading_blocks_completion(sources, monkeypatch, tmp_path, capsys):
    empty = tmp_path / "empty.json"
    empty.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(sources, "FILE", empty)
    assert sources.main([]) == 1
    assert "gdpr" in capsys.readouterr().out
    assert sources.main(["--print"]) == 0
    assert "Pending" in capsys.readouterr().out


@pytest.mark.parametrize("field,bad", [
    ("url", "http://docs.aws.amazon.com/x"), ("url", "https://docs.aws.amazon.com.evil.invalid/x"),
    ("url", "https://docs.aws.amazon.com@evil.invalid/x"), ("url", "https://docs.aws.amazon.com/x)[other](y"),
    ("url", "https://cloud.google.com/x"), ("url", "https://docs.aws.amazon.com/x\n"),
    ("read_on", "2026-02-30"), ("read_on", "9999-12-31"), ("read_on", None), ("read_on", "2026-12-30T00:00:00"),
    ("title", "[bad](file:///private)"), ("title", "x | y"), ("title", ""), ("note", "extra"),
])
def test_unsafe_or_incomplete_reading_fails(sources, field, bad):
    data = sources.load(sources.FILE)
    data["aws-privacy"][field] = bad
    with pytest.raises(ValueError):
        sources.content(data)


@pytest.mark.parametrize("key,field,value", [
    ("eu-act", "read_on", "2026-01-28"),
    ("aws-terms", "read_on", "2026-01-28"),
    ("eu-act", "url", "https://publications.europa.eu/resource/celex/32024R1690"),
    ("aws-terms", "url", "https://aws.amazon.com/example-not-in-record/"),
])
def test_prior_reading_cannot_be_altered_or_reassigned(sources, key, field, value):
    data = sources.load(sources.FILE)
    data[key][field] = value
    with pytest.raises(ValueError):
        sources.content(data)


def test_same_document_cannot_fill_two_slots(sources):
    data = sources.load(sources.FILE)
    data["aws-privacy"] = data["aws-haiku"]
    with pytest.raises(ValueError, match="repeated"):
        sources.content(data)


@pytest.mark.parametrize("bad", [[], {"unrecognized": {}}])
def test_unknown_inventory_is_rejected(sources, bad):
    with pytest.raises(ValueError):
        sources.content(bad)


def test_invalid_input_is_not_printed(sources, tmp_path, monkeypatch, capsys):
    invalid = tmp_path / "invalid.json"
    invalid.write_text('{"private-marker": {}, "private-marker": {}}', encoding="utf-8")
    monkeypatch.setattr(sources, "FILE", invalid)
    assert sources.main(["--print"]) == 1
    output = capsys.readouterr()
    assert "private-marker" not in output.out + output.err


def test_stale_inventory_fails_without_rewriting(sources, tmp_path, monkeypatch, capsys):
    page = tmp_path / "inventory.md"
    page.write_text("stale", encoding="utf-8")
    monkeypatch.setattr(sources, "PAGE", page)
    assert sources.main([]) == 1
    assert "--print" in capsys.readouterr().out
    assert page.read_text(encoding="utf-8") == "stale"
