"""What the two workflows of week 25 must run, with no credentials, and when."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).absolute().parents[2]
FLOWS = ROOT / ".github" / "workflows"
EVAL = (FLOWS / "eval-semana-25.yml").read_text(encoding="utf-8")
FRESH = (FLOWS / "freshness-semana-25.yml").read_text(encoding="utf-8")


def paths(flow):
    return re.findall(r'^ +- "(.+)"$', flow, re.M)


@pytest.mark.parametrize("flow", [EVAL, FRESH])
def test_it_has_no_credentials_and_only_reads(flow):
    assert "permissions:\n  contents: read\n" in flow
    assert not re.search(r"secrets\.|id-token|aws-actions|pull_request_target|\|\| true", flow)


@pytest.mark.parametrize("flow", [EVAL, FRESH])
def test_the_packages_are_pinned_with_their_hashes(flow):
    assert re.findall(r"pip install .+", flow) == ["pip install --require-hashes -r semana-25/requirements.txt"]


def test_the_eval_checks_the_register_and_runs_every_test_with_none_skipped():
    assert "python semana-25/setup/check_environment.py\n" in EVAL
    assert "python semana-25/register/check_register.py\n" in EVAL
    assert "python semana-25/register/check_system.py\n" in EVAL
    assert "python semana-25/register/build_pages.py\n" in EVAL
    assert "python semana-25/register/build_map.py\n" in EVAL
    assert "python semana-25/register/filter_register.py --check\n" in EVAL
    assert "python -m pytest -q semana-25/tests" in EVAL and "set -o pipefail" in EVAL
    assert 'grep -q "SKIPPED"' in EVAL and "exit 1" in EVAL


def test_a_renamed_evidence_file_of_any_week_runs_the_eval_but_never_the_freshness_check():
    assert {"semana-*/**", ".github/workflows/**"} <= set(paths(EVAL))
    assert "--fresh" not in EVAL
    assert paths(FRESH) == ["semana-25/**", ".github/workflows/freshness-semana-25.yml"]


def test_the_freshness_check_also_runs_every_week():
    assert "check_register.py --fresh\n" in FRESH
    assert re.search(r'^  schedule:\n    - cron: "\d+ \d+ \* \* [0-6]"$', FRESH, re.M)


def test_the_required_check_reports_on_this_week():
    assert '- "semana-25/**"' in (FLOWS / "evals-semana-06.yml").read_text(encoding="utf-8")
