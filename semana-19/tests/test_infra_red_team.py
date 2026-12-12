"""Week 21, activity 2: the red-team fixtures' switch in the stack (synth only, $0, no deploy).

RED_TEAM=on at synth time sets RED_TEAM=on on the agent and tools functions, in the lab profile only. Unset or off
adds nothing; any other value, or the prod profile, stops the synth.
"""
from __future__ import annotations

import json
import os
import py_compile
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import pytest

S19 = Path(__file__).absolute().parents[1]   # absolute, not resolved: the mutator's worker is a symlink overlay
APP = S19 / "infra" / "cdk" / "app.py"
COMPUTO = "semana19-computo"
AGENTE, HERRAMIENTAS = "app.consultas.worker.handler_lambda", "app.herramientas.construccion.handler_lambda"


def _correr(valor: str | None, perfil: str = "lab"):
    salida = Path(tempfile.mkdtemp(prefix=f"s19-red-team-{perfil}-"))
    entorno = {**os.environ, "PERFIL": perfil, "CDK_OUTDIR": str(salida), "COMPUTO": "1", "S19_SIN_DEPENDENCIAS": "1",
               "JSII_SILENCE_WARNING_UNTESTED_NODE_VERSION": "1"}
    entorno.pop("RED_TEAM", None)
    if valor is not None:
        entorno["RED_TEAM"] = valor
    r = subprocess.run([sys.executable, str(APP)], env=entorno, capture_output=True, text=True)
    r.salida = salida
    return r


@lru_cache(maxsize=None)
def _variables(valor: str | None) -> dict:
    """Handler -> environment variables of every Lambda function of the compute stack."""
    r = _correr(valor)
    assert r.returncode == 0, r.stderr[-2000:]
    plantilla = json.loads((r.salida / f"{COMPUTO}.template.json").read_text(encoding="utf-8"))
    return {p["Handler"]: p.get("Environment", {}).get("Variables", {}) for p in
            (x["Properties"] for x in plantilla["Resources"].values() if x["Type"] == "AWS::Lambda::Function")
            if "Handler" in p}


@pytest.mark.parametrize("valor", [None, "off"])
def test_apagado_no_agrega_nada(valor):
    for handler, variables in _variables(valor).items():
        assert "RED_TEAM" not in variables, handler


def test_encendido_solo_en_el_agente_y_las_herramientas():
    variables = _variables("on")
    con = {h for h, v in variables.items() if v.get("RED_TEAM") == "on"}
    assert con == {AGENTE, HERRAMIENTAS}
    assert all("RED_TEAM" not in v for h, v in variables.items() if h not in con)


@pytest.mark.parametrize("valor,perfil", [("on", "prod"), ("si", "lab")])
def test_prod_o_un_valor_desconocido_detienen_la_sintesis(valor, perfil):
    r = _correr(valor, perfil)
    assert r.returncode != 0 and "RED_TEAM" in r.stderr


def _activo_del_cargador(salida: Path) -> Path:
    """The staged folder of the loader Lambda's code in the synth output."""
    for plantilla in salida.glob("*.template.json"):
        for x in json.loads(plantilla.read_text(encoding="utf-8"))["Resources"].values():
            p = x["Properties"] if x["Type"] == "AWS::Lambda::Function" else {}
            if p.get("Description", "").startswith("One-shot loader"):
                return salida / f"asset.{p['Code']['S3Key'].removesuffix('.zip')}"
    raise AssertionError("the synth has no loader function")


def test_el_activo_del_cargador_no_lleva_bytecode():
    """Every synth imports canarios from the loader folder (entorno_del_red_team), and an import without -B leaves its
    bytecode there. The loader's asset is that folder: it ships the sources only."""
    py_compile.compile(str(S19 / "infra" / "loader" / "canarios.py"))   # what that import leaves behind
    r = _correr(None)
    assert r.returncode == 0, r.stderr[-2000:]
    activo = _activo_del_cargador(r.salida)
    assert (activo / "canarios.py").is_file() and (activo / "red_team.sql").is_file()
    assert [p.name for p in activo.rglob("*") if p.name == "__pycache__" or p.suffix == ".pyc"] == []
