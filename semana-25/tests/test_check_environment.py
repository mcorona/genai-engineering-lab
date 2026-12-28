"""The readiness check names what is missing, and the pins agree with the dependency group."""
import re
import tomllib

import check_environment as ce


def test_this_environment_is_ready():
    assert ce.problems(ce.PINS, ce.EVIDENCE, ce.ROOT) == []
    assert ce.main() == 0


def test_a_wrong_version_a_missing_package_and_a_missing_file_are_named(tmp_path):
    found = ce.problems({"pytest": "0.0.1", "no-such-package-s25": "1.0"}, ("no/such/file.md",), tmp_path)
    assert len(found) == 3
    assert re.fullmatch(r"pytest: 0\.0\.1 expected, [\d.]+ installed", found[0])
    assert found[1:] == ["no-such-package-s25: 1.0 expected, none installed", "missing evidence file: no/such/file.md"]


def test_a_problem_fails_the_command(monkeypatch, capsys):
    monkeypatch.setattr(ce, "EVIDENCE", ("no/such/file.md",))
    assert ce.main() == 1
    assert "missing evidence file" in capsys.readouterr().out


def test_the_pins_are_the_dependency_group():
    group = tomllib.loads((ce.ROOT / "pyproject.toml").read_text(encoding="utf-8"))["dependency-groups"]["semana25"]
    pins = [f"{name}=={version}" for name, version in ce.PINS.items()]
    assert group == pins
    exported = (ce.WEEK / "requirements.txt").read_text(encoding="utf-8")
    assert all(f"\n{pin} \\\n    --hash=sha256:" in exported for pin in pins)
