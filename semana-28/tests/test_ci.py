"""The Week 28 job must run on its inputs, cannot ask for credentials, and cannot pass with skipped tests."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/eval-semana-28.yml"
REQUIRED = ROOT / ".github/workflows/evals-semana-06.yml"


def load(path):
    return yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def test_the_required_check_reports_on_this_week():
    assert "semana-28/**" in load(REQUIRED)["on"]["pull_request"]["paths"]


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


def test_the_job_checks_the_exam_map_and_writes_nothing():
    job, = load(WORKFLOW)["jobs"].values()
    lines = [line.strip() for step in job["steps"] for line in step.get("run", "").splitlines()]
    assert ".venv/bin/python -B semana-28/exam/build_exam_map.py" in lines
    assert not any("--write" in line for line in lines)


def test_the_job_cannot_pass_without_running_every_test():
    job, = load(WORKFLOW)["jobs"].values()
    assert "if" not in job
    assert all(not {"if", "continue-on-error"}.intersection(step) for step in job["steps"])
    suite, = (step["run"] for step in job["steps"] if "pytest" in step.get("run", ""))
    assert all(part in suite for part in ("semana-28/tests", "pipefail", "-rs", "SKIPPED", "exit 1"))
