"""Week 20, activity 7: X-Ray traces chosen at synth time with TRAZAS_OTLP (ADR 0019).

Runs in the spike-iac job (needs aws-cdk-lib). With TRAZAS_OTLP absent or off the templates are today's: no tracing,
no X-Ray statement on the compute roles, no xray:PutSpans in the boundary. With on: active tracing on exactly the
questions, agent and tools functions; each of their roles gets one statement, Sid TrazasAXRay, with the X-Ray write
actions on '*' (they have no resource type) and nothing to read; only the agent, which sends its spans to the OTLP
endpoint, also gets xray:PutSpans; the boundary allows it and stays under IAM's limit; cdk-nag stays at zero with the
register's reason on each suppression."""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
APP = S19 / "infra" / "cdk" / "app.py"
sys.path.insert(0, str(APP.parent))
from excepciones import EXCEPCIONES  # noqa: E402

COMPUTO, CONTROL = "semana19-computo", "semana19-control"
CONSULTAS, AGENTE, HERRAMIENTAS = ("app.consultas.api.handler_lambda", "app.consultas.worker.handler_lambda",
                                   "app.herramientas.construccion.handler_lambda")
TRAZADAS = (CONSULTAS, AGENTE, HERRAMIENTAS)
ESCRITURA = ["xray:PutTelemetryRecords", "xray:PutTraceSegments"]


def _correr(valor: str | None, perfil: str = "lab"):
    salida = Path(tempfile.mkdtemp(prefix=f"s19-trazas-{perfil}-"))
    entorno = {**os.environ, "PERFIL": perfil, "CDK_OUTDIR": str(salida), "COMPUTO": "1", "S19_SIN_DEPENDENCIAS": "1",
               "JSII_SILENCE_WARNING_UNTESTED_NODE_VERSION": "1"}
    entorno.pop("TRAZAS_OTLP", None)
    if valor is not None:
        entorno["TRAZAS_OTLP"] = valor
    r = subprocess.run([sys.executable, str(APP)], env=entorno, capture_output=True, text=True)
    r.salida = salida
    return r


@lru_cache(maxsize=None)
def _ensamblado(valor: str | None, perfil: str = "lab") -> dict:
    r = _correr(valor, perfil)
    assert r.returncode == 0, r.stderr[-2000:]
    plantillas = {n: json.loads((r.salida / f"{n}.template.json").read_text(encoding="utf-8")) for n in (COMPUTO, CONTROL)}
    nag = {n: list(csv.DictReader((r.salida / f"AwsSolutions--{n}-NagReport.csv").open(encoding="utf-8")))
           for n in (COMPUTO, CONTROL)}
    return {"plantillas": plantillas, "nag": nag}


def _funciones(pl: dict) -> dict:
    """Handler -> function properties, for every Lambda function of the compute stack."""
    return {r["Properties"]["Handler"]: r["Properties"] for r in pl[COMPUTO]["Resources"].values()
            if r["Type"] == "AWS::Lambda::Function" and "Handler" in r["Properties"]}


def _declaraciones_del_rol(pl: dict, funcion: dict) -> list[dict]:
    rol = funcion["Role"]["Fn::GetAtt"][0]
    return [s for r in pl[COMPUTO]["Resources"].values() if r["Type"] == "AWS::IAM::Policy"
            and {"Ref": rol} in r["Properties"].get("Roles", []) for s in r["Properties"]["PolicyDocument"]["Statement"]]


def _acciones(st: dict) -> list[str]:
    a = st["Action"]
    return sorted([a] if isinstance(a, str) else a)


def _xray(pl: dict) -> list[dict]:
    """Every statement naming an X-Ray action on the role of a Lambda function of the compute stack. The approval
    state machine traces with X-Ray since week 17 and keeps its own statement; it is not a function."""
    return [s for f in _funciones(pl).values() for s in _declaraciones_del_rol(pl, f) if "xray:" in json.dumps(s["Action"])]


def _limite(pl: dict) -> dict:
    (limite,) = [r for r in pl[CONTROL]["Resources"].values() if r["Type"] == "AWS::IAM::ManagedPolicy"
                 and r["Properties"].get("ManagedPolicyName") == "semana19-limite"]
    return limite["Properties"]["PolicyDocument"]


def _acciones_del_limite(pl: dict) -> set[str]:
    return {a for s in _limite(pl)["Statement"] for a in ([s["Action"]] if isinstance(s["Action"], str) else s["Action"])}


# --- off is today's ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("valor", [None, "off"])
def test_off_traces_nothing_and_grants_nothing(valor):
    pl = _ensamblado(valor)["plantillas"]
    for handler, f in _funciones(pl).items():
        assert "TracingConfig" not in f, handler
        assert "TRAZAS_OTLP" not in f.get("Environment", {}).get("Variables", {}), handler
    assert _xray(pl) == []
    assert "xray:PutSpans" not in _acciones_del_limite(pl)


def test_an_unknown_value_stops_the_synth():
    r = _correr("si")
    assert r.returncode != 0
    assert "unknown TRAZAS_OTLP: si" in r.stderr


# --- on ---------------------------------------------------------------------------------------------------------------


def test_on_traces_exactly_the_questions_agent_and_tools_functions():
    funciones = _funciones(_ensamblado("on")["plantillas"])
    assert set(TRAZADAS) <= set(funciones)
    for handler, f in funciones.items():
        esperado = {"Mode": "Active"} if handler in TRAZADAS else None
        assert f.get("TracingConfig") == esperado, handler


def test_on_sends_the_otlp_copy_only_from_the_agent():
    funciones = _funciones(_ensamblado("on")["plantillas"])
    for handler, f in funciones.items():
        valor = f.get("Environment", {}).get("Variables", {}).get("TRAZAS_OTLP")
        assert valor == ("on" if handler == AGENTE else None), handler


@pytest.mark.parametrize("handler,acciones", [
    (CONSULTAS, ESCRITURA), (HERRAMIENTAS, ESCRITURA), (AGENTE, sorted(ESCRITURA + ["xray:PutSpans"]))])
def test_on_each_traced_role_gets_one_statement_with_only_the_x_ray_writes(handler, acciones):
    pl = _ensamblado("on")["plantillas"]
    xray = [s for s in _declaraciones_del_rol(pl, _funciones(pl)[handler]) if "xray:" in json.dumps(s["Action"])]
    assert len(xray) == 1, xray
    (st,) = xray
    assert st["Sid"] == "TrazasAXRay"
    assert st["Effect"] == "Allow" and st["Resource"] == "*" and "Condition" not in st
    assert _acciones(st) == acciones


def test_on_grants_x_ray_to_no_other_role_and_nothing_to_read():
    pl = _ensamblado("on")["plantillas"]
    sts = _xray(pl)
    assert len(sts) == len(TRAZADAS)
    for st in sts:
        assert st["Sid"] == "TrazasAXRay"
        assert not any(a.startswith(("xray:Get", "xray:BatchGet", "xray:List")) or a == "xray:*" for a in _acciones(st))


@pytest.mark.parametrize("perfil", ["lab", "prod"])
def test_on_the_boundary_allows_put_spans_and_fits_iams_limit(perfil):
    pl = _ensamblado("on", perfil)["plantillas"]
    assert "xray:PutSpans" in _acciones_del_limite(pl)
    from test_infra_cdk import _resuelto
    assert len(json.dumps(_resuelto(_limite(pl)), separators=(",", ":"))) <= 6144


@pytest.mark.parametrize("perfil", ["lab", "prod"])
def test_on_keeps_cdk_nag_at_zero_with_the_registers_reason(perfil):
    nag = _ensamblado("on", perfil)["nag"]
    for pila, informe in nag.items():
        assert [r for r in informe if r["Compliance"] == "Non-Compliant"] == [], pila
    razones = [r["Exception Reason"] for r in nag[COMPUTO] if r["Rule ID"] == "AwsSolutions-IAM5"
               and r["Compliance"] == "Suppressed" and "TrazasAXRay" in r["Exception Reason"]]
    assert razones, "no IAM5 suppression names TrazasAXRay"
    assert all(f"TrazasAXRay: {EXCEPCIONES['TrazasAXRay']}" in r for r in razones)
