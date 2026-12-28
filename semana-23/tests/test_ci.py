"""What `eval-semana-23` must run, and that it runs when a file the map cites changes."""
import re
from pathlib import Path

import build_map

ROOT = Path(__file__).absolute().parents[2]
FLOWS = ROOT / ".github" / "workflows"
FLOW = (FLOWS / "eval-semana-23.yml").read_text(encoding="utf-8")


def test_it_has_no_credentials_and_only_reads():
    assert "permissions:\n  contents: read\n" in FLOW
    assert not re.search(r"secrets\.|id-token|aws-actions|pull_request_target", FLOW)


def test_actions_and_packages_are_pinned():
    uses = re.findall(r"uses: (\S+)", FLOW)
    assert uses and all(re.fullmatch(r"[\w/-]+@[0-9a-f]{40}", action) for action in uses)
    packages = re.search(r"pip install (.+)", FLOW)[1].split()
    assert packages and all(re.fullmatch(r'"[\w-]+==[\d.]+"', package) for package in packages)


def test_it_checks_the_map_and_runs_every_test_with_none_skipped():
    assert "python semana-23/skill_map/build_map.py\n" in FLOW
    assert "python -m pytest -q semana-23/tests" in FLOW and "set -o pipefail" in FLOW
    assert 'grep -q "SKIPPED"' in FLOW and "exit 1" in FLOW and "|| true" not in FLOW


def test_it_runs_when_any_cited_file_changes():
    tops = {item["path"].split("/")[0] for row in build_map.load()[0] for item in row["evidence"]}
    patterns = re.findall(r'^ +- "(.+)"$', FLOW, re.M)
    assert {"semana-*/**", ".github/workflows/**"} <= set(patterns)
    assert all(top.startswith("semana-") or f"{top}/**" in patterns or f"{top}/workflows/**" in patterns for top in tops)


def test_the_required_check_reports_on_this_week():
    assert '- "semana-23/**"' in (FLOWS / "evals-semana-06.yml").read_text(encoding="utf-8")
