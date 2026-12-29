"""What the workflow of week 26 must run, with no credentials, and when."""
import re
from pathlib import Path

FLOWS = Path(__file__).absolute().parents[2] / ".github" / "workflows"


def flow(name):
    return (FLOWS / name).read_text(encoding="utf-8")


def test_it_has_no_credentials_and_only_reads():
    text = flow("eval-semana-26.yml")
    assert "permissions:\n  contents: read\n" in text
    assert not re.search(r"secrets\.|id-token|aws-actions|pull_request_target|\|\| true", text)


def test_the_packages_are_week_25s_with_their_hashes():
    assert re.findall(r"pip install .+", flow("eval-semana-26.yml")) == ["pip install --require-hashes -r semana-25/requirements.txt"]


def test_it_runs_each_check_and_every_test_with_none_skipped():
    text = flow("eval-semana-26.yml")
    assert "python semana-26/toolkit/check_references.py\n" in text
    assert "python semana-26/toolkit/check_assessment.py\n" in text
    assert "python semana-26/toolkit/build_assessment.py\n" in text
    assert "python semana-26/toolkit/build_controls.py\n" in text
    assert "python semana-26/toolkit/build_template.py\n" in text
    assert "python -m pytest -q semana-26/tests" in text and "set -o pipefail" in text
    assert 'grep -q "SKIPPED"' in text and "exit 1" in text


def test_a_change_in_a_cited_file_of_any_week_runs_it():
    assert {"semana-*/**", ".github/workflows/**"} <= set(re.findall(r'^ +- "(.+)"$', flow("eval-semana-26.yml"), re.M))


def test_the_required_check_reports_on_this_week():
    assert '- "semana-26/**"' in flow("evals-semana-06.yml")
