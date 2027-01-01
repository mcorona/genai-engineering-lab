"""The offline job must run on its inputs and cannot ask for cloud credentials."""
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/eval-semana-27.yml"


CHECKERS = ("toolkit/build_handoff.py", "toolkit/build_sources.py", "toolkit/build_privacy.py", "toolkit/build_providers.py",
            "toolkit/build_checklist.py", "toolkit/dangerous_requests.py", "dangerous/dangerous_report.py",
            "fairness/run_offline.py", "fairness/live_report.py", "fairness/fixes_report.py")


def test_ci_checks_every_generated_page_and_runs_nothing_paid():
    lines = [line.strip() for line in WORKFLOW.read_text(encoding="utf-8").splitlines()]
    assert [line for line in lines if line.startswith(".venv/bin/python -B semana-27/")] == [
        f".venv/bin/python -B semana-27/{checker}" for checker in CHECKERS]
    assert all((ROOT / "semana-27" / checker).is_file() for checker in CHECKERS)
    assert not any(word in line for line in lines for word in ("--si", "--write", "live_agent", "live_bedrock"))


def test_the_readme_links_every_result_page():
    readme = (ROOT / "semana-27/README.md").read_text(encoding="utf-8")
    missing = [page.name for page in (ROOT / "semana-27/results").glob("*.md") if f"(results/{page.name}" not in readme]
    assert missing == []


def test_offline_job_contract():
    assert WORKFLOW.is_file(), "missing Week 27 workflow"
    workflow = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    assert {"semana-*/**", ".github/workflows/**", "pyproject.toml", "uv.lock"} <= set(paths)
    assert workflow["permissions"] == {"contents": "read"}
    assert not {"pull_request_target", "workflow_run"}.intersection(workflow["on"])
    job, = workflow["jobs"].values()
    assert "permissions" not in job and "if" not in job
    assert "secrets." not in str(workflow) and "id-token" not in str(workflow)
    steps = job["steps"]
    assert all(not {"if", "continue-on-error"}.intersection(step) for step in steps)
    scripts = [step["run"] for step in steps if "run" in step]
    assert any("setup/check_environment.py" in command for command in scripts)
    lock = tomllib.loads((ROOT / "uv.lock").read_bytes().decode())
    locked, = (package["version"] for package in lock["package"] if package["name"] == "psycopg")
    assert any("uv pip install" in command and f"'psycopg[binary]=={locked}'" in command for command in scripts)
    suite, = (command for command in scripts if "pytest" in command)
    assert all(part in suite for part in ("semana-27/tests", "pipefail", "-rs", "SKIPPED", "exit 1"))
