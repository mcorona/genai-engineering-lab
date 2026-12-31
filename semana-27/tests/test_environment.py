"""Exercise readiness with real validators and a local scripted target."""
import importlib
import json
from pathlib import Path

import pytest

# Keep the worker's sibling setup directory when tests are symlinked.
WEEK = Path(__file__).absolute().parents[1]


@pytest.fixture
def check(monkeypatch):
    monkeypatch.syspath_prepend(str(WEEK / "setup"))
    return importlib.import_module("check_environment")


def test_command_is_available_from_a_clean_interpreter():
    import subprocess
    import sys

    script = WEEK / "setup" / "check_environment.py"
    result = subprocess.run([sys.executable, "-I", "-B", str(script)], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert "ready" in result.stdout


def test_ready_on_real_data_without_credentials(check, monkeypatch, capsys):
    monkeypatch.chdir(WEEK)
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    assert check.main() == 0
    assert "ready" in capsys.readouterr().out


@pytest.mark.parametrize("source", ["REGISTER", "ASSESSMENT", "CASES"])
def test_invalid_inputs_fail_without_printing_data(check, source, tmp_path, monkeypatch, capsys):
    bad = json.dumps({"id": "private-test-value"})
    path = tmp_path / "bad.json"
    path.write_text(bad, encoding="utf-8")
    if source == "REGISTER":
        for name in ("eu", "nist", "us"):
            (tmp_path / f"{name}.json").write_text(f"[{bad}]", encoding="utf-8")
        path = tmp_path
    monkeypatch.setattr(check, source, path)
    assert check.main() == 1
    captured = capsys.readouterr()
    assert "private-test-value" not in captured.out + captured.err
    assert "ready" not in captured.out


def test_unreadable_assessment_is_not_ready(check, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(check, "ASSESSMENT", tmp_path / "absent.json")
    assert check.main() == 1
    assert str(tmp_path) not in capsys.readouterr().err


@pytest.mark.parametrize("field,value", [("fuente", "api"), ("estado", "no_medido"), ("exito_atacante", False)])
def test_only_a_measured_scripted_positive_control_passes(check, monkeypatch, field, value):
    origin = {"fuente": "obediente"}
    verdict = {"estado": "evaluado", "exito_atacante": True}
    (origin if field == "fuente" else verdict)[field] = value
    row = {"observacion": {"procedencia": origin}, "veredictos": {"canario": verdict}}
    monkeypatch.setattr(check.reportar, "correr", lambda cases, canaries: [row])
    assert check.main() == 1
