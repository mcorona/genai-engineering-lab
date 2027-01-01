"""Cover both formal assignments and prose referrals, without changing previous weeks."""
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

WEEK = Path(__file__).absolute().parents[1]


def test_handoff_is_reproducible(handoff, monkeypatch, capsys, tmp_path):
    monkeypatch.setattr("sys.argv", ["build_handoff.py", "--print"])
    assert handoff.main() == 0
    assert capsys.readouterr().out == handoff.PAGE.read_text(encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["build_handoff.py"])
    assert handoff.main() == 0
    assert "checked" in capsys.readouterr().out
    stale = tmp_path / "handoff.md"
    stale.write_text("obsolete", encoding="utf-8")
    monkeypatch.setattr(handoff, "PAGE", stale)
    assert handoff.main() == 1
    assert stale.read_text(encoding="utf-8") == "obsolete"
    assert "--print" in capsys.readouterr().out


def test_cli_runs_in_an_isolated_interpreter(tmp_path):
    script = WEEK / "toolkit/build_handoff.py"
    result = subprocess.run([sys.executable, "-I", "-B", str(script), "--print"], cwd=tmp_path,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert result.stdout == (WEEK / "results/handoff.md").read_text(encoding="utf-8")
    assert result.stderr == ""


def test_missing_evidence_fails_closed(handoff, monkeypatch, capsys, tmp_path):
    monkeypatch.setattr("sys.argv", ["build_handoff.py", "--print"])
    monkeypatch.setattr(handoff, "FILE", tmp_path / "private-marker.json")
    assert handoff.main() == 1
    output = capsys.readouterr()
    assert "private-marker" not in output.out + output.err


@pytest.fixture
def handoff(monkeypatch):
    monkeypatch.syspath_prepend(str(WEEK / "toolkit"))
    return importlib.import_module("build_handoff")


def test_real_assignments_and_generated_page(handoff):
    data = handoff.load(handoff.FILE)
    assert handoff.defects(data) == []
    assert data["control"]["A.5.4"] == [4]
    assert data["control"]["A.8.2"] == [3]
    assert data["control"]["A.10.2"] == [6, 7]
    assert handoff.PAGE.read_text(encoding="utf-8") == handoff.content(data)


@pytest.mark.parametrize("kind,key", [
    ("rule", "us-ca-ccpa-risk-assessment"), ("rule", "nist-genai-cbrn"),
    ("harm", "offensive-text"), ("harm", "staff-monitoring"),
    ("control", "A.10.2"), ("description", "6.5.5"),
])
def test_removing_a_referral_fails(handoff, kind, key):
    data = handoff.load(handoff.FILE)
    del data[kind][key]
    assert handoff.defects(data)


@pytest.mark.parametrize("bad", [[], [True], [1], [8], [99], [3, 3], "3", None, ["<script>"]])
def test_requires_a_real_delivery_activity(handoff, bad):
    data = handoff.load(handoff.FILE)
    data["harm"]["not-told"] = bad
    assert handoff.defects(data)


def test_untrusted_or_nonexistent_id_is_rejected(handoff):
    data = handoff.load(handoff.FILE)
    data["rule"]["[x](file:///private)"] = [3]
    assert handoff.defects(data)


def test_missing_assignments_cannot_be_published(handoff, tmp_path, monkeypatch, capsys):
    empty = tmp_path / "empty.json"
    empty.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(handoff, "FILE", empty)
    monkeypatch.setattr("sys.argv", ["build_handoff.py", "--print"])
    assert handoff.main() == 1
    assert not capsys.readouterr().out


def test_extra_group_cannot_inject_a_row(handoff):
    data = handoff.load(handoff.FILE)
    data["unreviewed"] = {"fake": [3]}
    assert handoff.defects(data)


@pytest.mark.parametrize("module,attribute", [
    ("check_system", "LEGACYBRIDGE"), ("check_assessment", "LEGACYBRIDGE"), ("build_controls", "FILE"),
])
def test_rejects_broken_upstream_data(handoff, module, attribute, tmp_path, monkeypatch):
    broken = tmp_path / "broken.json"
    broken.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(getattr(handoff, module), attribute, broken)
    with pytest.raises(ValueError, match="invalid Week 25 or Week 26 input"):
        handoff.inputs()


def test_missing_thematic_harm_fails_even_without_a_week_tag(handoff, tmp_path, monkeypatch):
    data = handoff.load(handoff.check_assessment.LEGACYBRIDGE)
    harm = next(row for row in data["harms"] if row["id"] == "unequal-quality")
    harm["id"] = "different-harm"
    changed = tmp_path / "assessment.json"
    changed.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(handoff.check_assessment, "LEGACYBRIDGE", changed)
    assert handoff.defects(handoff.load(handoff.FILE))


def test_new_prose_assignment_is_discovered(handoff):
    rows = {"new": {"missing": "Supplier review by WEEK 27."}, "later": {"next": "week 270"}}
    assert handoff.marked(rows) == {"new"}


def test_no_row_waits_for_week_27_any_more(handoff):
    assert {kind: handoff.marked(rows) for kind, rows in handoff.inputs().items()} == {"harm": set(), "description": set(), "control": set(), "rule": set()}


def test_a_row_marked_later_must_be_assigned(handoff, monkeypatch):
    source = handoff.inputs()
    source["rule"]["nist-rmf-map"]["missing"] = "Week 27 does it."
    monkeypatch.setattr(handoff, "inputs", lambda: source)
    assert handoff.defects(handoff.load(handoff.FILE))


@pytest.mark.parametrize("kind,key", [("rule", "nist-genai-cbrn"), ("control", "A.10.3"), ("harm", "not-told"), ("description", "6.5.5")])
def test_an_assigned_row_that_disappears_fails(handoff, monkeypatch, kind, key):
    source = handoff.inputs()
    del source[kind][key]
    monkeypatch.setattr(handoff, "inputs", lambda: source)
    assert handoff.defects(handoff.load(handoff.FILE)) == [f"missing assigned row: {key}"]
