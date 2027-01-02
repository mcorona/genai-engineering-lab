"""The Week 29 job must run on its inputs, cannot ask for credentials, and cannot pass with skipped tests."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/eval-semana-29.yml"
REQUIRED = ROOT / ".github/workflows/evals-semana-06.yml"


def load(path):
    return yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def test_the_required_check_reports_on_this_week():
    assert "semana-29/**" in load(REQUIRED)["on"]["pull_request"]["paths"]


def test_the_job_runs_on_its_inputs():
    events = load(WORKFLOW)["on"]
    assert list(events) == ["pull_request"]
    assert {"semana-*/**", ".github/workflows/**", "pyproject.toml", "uv.lock"} <= set(events["pull_request"]["paths"])


def test_the_job_has_no_credentials_and_only_pinned_actions():
    workflow = load(WORKFLOW)
    job, = workflow["jobs"].values()
    assert workflow["permissions"] == {"contents": "read"} and "permissions" not in job
    assert not any(word in str(workflow) for word in ("secrets.", "id-token"))
    actions = [step for step in job["steps"] if "uses" in step]
    assert actions and all(re.fullmatch(r"actions/[\w-]+@[0-9a-f]{40}", step["uses"]) for step in actions)
    checkout, = (step for step in actions if step["uses"].startswith("actions/checkout@"))
    assert checkout["with"]["persist-credentials"] == "false"


def test_the_job_checks_the_page_runs_every_test_and_writes_nothing():
    job, = load(WORKFLOW)["jobs"].values()
    lines = [line.strip() for step in job["steps"] for line in step.get("run", "").splitlines()]
    assert ".venv/bin/python -B semana-29/baseline/roi.py" in lines
    assert any("pytest -q semana-29/tests" in line for line in lines) and any('"SKIPPED"' in line and "exit 1" in line for line in lines)
    assert not any("--write" in line for line in lines)
