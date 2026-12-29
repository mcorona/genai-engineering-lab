"""The governance documents are drafts until somebody signs, and what they tell an operator to run exists in the code."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).absolute().parents[2]
FOLDER = ROOT / "semana-26" / "governance"
INCIDENTS = "incident_procedure.md"
STACK = (ROOT / "semana-19" / "infra" / "cdk" / "app.py").read_text(encoding="utf-8")


def read(name):
    return (FOLDER / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["ai_policy.md", "forbidden_uses.md", "literacy_plan.md", INCIDENTS])
def test_each_document_is_a_draft_that_names_its_owner_and_is_not_legal_advice(name):
    head = read(name).split("\n## ")[0]
    assert "**Status: draft, not signed.**" in head and "Not legal advice" in head
    assert re.search(r"\*\*Owner:\*\* the (system owner|privacy lead|operator|builder)", head)


def test_the_switch_names_functions_that_the_stack_creates():
    names = re.findall(r"\bFuncion[A-Z]\w+", read(INCIDENTS))
    assert set(names) == {"FuncionConsultas", "FuncionAgente", "FuncionHerramientas", "FuncionAprobar"}
    assert "for name in FuncionConsultas FuncionAgente FuncionHerramientas FuncionAprobar; do" in read(INCIDENTS)
    assert all(f'self, "{name}"' in STACK for name in names)


def test_the_limits_to_put_back_are_the_deployed_ones():
    page = read(INCIDENTS)
    profiles = json.loads((ROOT / "semana-19" / "spike" / "perfiles.json").read_text(encoding="utf-8"))
    for name, key in (("FuncionConsultas", "consultas"), ("FuncionAgente", "agente")):
        limits = {profiles[profile]["capacidad"]["concurrencia"][key] for profile in ("lab", "prod")}
        assert len(limits) == 1 and f"| `{name}` | {limits.pop()} |" in page
    for name in ("FuncionHerramientas", "FuncionAprobar"):
        block = STACK.split(f'self, "{name}"')[1].split("description=")[0]
        limit = re.search(r"reserved_concurrent_executions=(\d+)", block)[1]
        assert f"| `{name}` | {limit} |" in page


def test_the_procedure_says_that_it_never_ran():
    assert "never been run on the deployed system" in " ".join(read(INCIDENTS).split())


def test_the_policy_defines_every_role_that_owns_a_treatment():
    data = json.loads((ROOT / "semana-26" / "assessments" / "legacybridge.json").read_text(encoding="utf-8"))
    policy = read("ai_policy.md").lower()
    assert all(f"| **{owner}** |" in policy for owner in {harm["treatment"]["owner"] for harm in data["harms"]})
