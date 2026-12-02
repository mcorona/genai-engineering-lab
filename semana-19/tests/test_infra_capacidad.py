"""Week 20, activity 6 (H1, H4; ADR 0017, ADR 0018): what the synthesized computo stack carries for capacity. Synthesis
only ($0, no AWS calls). Needs aws-cdk-lib (spike-iac job).

- every route of the HTTP API has its own rate and burst from spike/perfiles.json, in lab and in prod;
- the agent's reserved concurrency, maximum event age and on-failure destination;
- the destination function: only UpdateItem on the questions table, nobody else may invoke it;
- the forced failure of the live test exists only when asked for, and only in lab.
The capacity slice of each profile is pinned in tests/instantaneas/capacidad_<perfil>.json.
"""
from __future__ import annotations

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
COMPUTO = "semana19-computo"
PERFILES = json.loads((S19 / "spike" / "perfiles.json").read_text(encoding="utf-8"))
INSTANTANEAS = Path(__file__).resolve().parent / "instantaneas"


def _sintetizar(perfil: str, **extra: str) -> subprocess.CompletedProcess:
    salida = Path(tempfile.mkdtemp(prefix=f"s19-capacidad-{perfil}-"))
    entorno = {k: v for k, v in os.environ.items() if k != "S19_FORZAR_FALLO"}
    entorno.update({"PERFIL": perfil, "CDK_OUTDIR": str(salida), "COMPUTO": "1", **extra})
    r = subprocess.run([sys.executable, str(APP)], env=entorno, capture_output=True, text=True)
    r.salida = salida
    return r


@lru_cache(maxsize=None)
def plantilla(perfil: str, falla: str = "") -> dict:
    r = _sintetizar(perfil, **({"S19_FORZAR_FALLO": falla} if falla else {}))
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads((r.salida / f"{COMPUTO}.template.json").read_text(encoding="utf-8"))


def recursos(perfil: str, tipo: str, falla: str = "") -> dict:
    return {n: x for n, x in plantilla(perfil, falla)["Resources"].items() if x["Type"] == tipo}


def funcion(perfil: str, prefijo: str, falla: str = "") -> tuple[str, dict]:
    (par,) = [(n, x) for n, x in recursos(perfil, "AWS::Lambda::Function", falla).items() if n.startswith(prefijo)]
    return par


def capacidad(perfil: str) -> dict:
    """The capacity slice of the synthesized stack: what the snapshot pins."""
    (etapa,) = recursos(perfil, "AWS::ApiGatewayV2::Stage").values()
    (config,) = recursos(perfil, "AWS::Lambda::EventInvokeConfig").values()
    agente = funcion(perfil, "FuncionAgente")[1]["Properties"]
    return {
        "etapa": {"DefaultRouteSettings": etapa["Properties"]["DefaultRouteSettings"],
                  "RouteSettings": etapa["Properties"]["RouteSettings"]},
        "agente": {"ReservedConcurrentExecutions": agente["ReservedConcurrentExecutions"],
                   "Timeout": agente["Timeout"],
                   "PLAZO_BUCLE_S": agente["Environment"]["Variables"]["PLAZO_BUCLE_S"],
                   "MARGEN_PLAZO_S": agente["Environment"]["Variables"]["MARGEN_PLAZO_S"],
                   "MaximumEventAgeInSeconds": config["Properties"]["MaximumEventAgeInSeconds"],
                   "MaximumRetryAttempts": config["Properties"]["MaximumRetryAttempts"]},
        "consultas": {"ReservedConcurrentExecutions":
                      funcion(perfil, "FuncionConsultas")[1]["Properties"]["ReservedConcurrentExecutions"],
                      "VENCIMIENTO_EN_CURSO_S":
                      funcion(perfil, "FuncionConsultas")[1]["Properties"]["Environment"]["Variables"]["VENCIMIENTO_EN_CURSO_S"]},
    }


@pytest.mark.parametrize("perfil", ["lab", "prod"])
def test_cada_ruta_lleva_su_rate_y_burst_del_perfil(perfil):
    cap = PERFILES[perfil]["capacidad"]["throttling"]
    (etapa,) = recursos(perfil, "AWS::ApiGatewayV2::Stage").values()
    rutas = {r["Properties"]["RouteKey"] for r in recursos(perfil, "AWS::ApiGatewayV2::Route").values()}
    ajustes = etapa["Properties"]["RouteSettings"]
    assert set(ajustes) == rutas and rutas
    for ruta in rutas:
        assert ajustes[ruta] == {"ThrottlingRateLimit": cap[ruta]["rate"], "ThrottlingBurstLimit": cap[ruta]["burst"]}
    assert etapa["Properties"]["DefaultRouteSettings"] == {"ThrottlingRateLimit": cap["$default"]["rate"],
                                                           "ThrottlingBurstLimit": cap["$default"]["burst"]}


@pytest.mark.parametrize("perfil", ["lab", "prod"])
def test_la_capacidad_sintetizada_coincide_con_su_instantanea(perfil):
    esperado = json.loads((INSTANTANEAS / f"capacidad_{perfil}.json").read_text(encoding="utf-8"))
    assert capacidad(perfil) == esperado


@pytest.mark.parametrize("perfil", ["lab", "prod"])
def test_el_agente_tiene_su_concurrencia_su_edad_maxima_y_su_destino_de_fallo(perfil):
    cap = PERFILES[perfil]["capacidad"]
    nombre_agente, agente = funcion(perfil, "FuncionAgente")
    nombre_fallo, _ = funcion(perfil, "FuncionFalloAgente")
    assert agente["Properties"]["ReservedConcurrentExecutions"] == cap["concurrencia"]["agente"]
    (config,) = recursos(perfil, "AWS::Lambda::EventInvokeConfig").values()
    p = config["Properties"]
    assert p["FunctionName"] == {"Ref": nombre_agente}
    assert p["MaximumEventAgeInSeconds"] == cap["edad_maxima_evento_s"] == 60
    assert p["MaximumRetryAttempts"] == 0
    assert p["DestinationConfig"] == {"OnFailure": {"Destination": {"Fn::GetAtt": [nombre_fallo, "Arn"]}}}


def test_el_destino_solo_actualiza_la_tabla_de_consultas_y_nadie_mas_lo_invoca():
    nombre_fallo, fallo = funcion("lab", "FuncionFalloAgente")
    rol = fallo["Properties"]["Role"]["Fn::GetAtt"][0]
    acciones = set()
    for pol in recursos("lab", "AWS::IAM::Policy").values():
        if {"Ref": rol} in pol["Properties"]["Roles"]:
            for d in pol["Properties"]["PolicyDocument"]["Statement"]:
                acciones |= set(d["Action"] if isinstance(d["Action"], list) else [d["Action"]])
    assert {a for a in acciones if not a.startswith("kms:")} == {"dynamodb:UpdateItem"}
    permisos = [p for p in recursos("lab", "AWS::Lambda::Permission").values()
                if p["Properties"]["FunctionName"] in ({"Fn::GetAtt": [nombre_fallo, "Arn"]}, {"Ref": nombre_fallo})]
    assert permisos == []
    assert fallo["Properties"]["Handler"] == "app.consultas.fallo.handler_lambda"


def test_el_agente_puede_invocar_su_destino_y_solo_ese():
    nombre_agente, agente = funcion("lab", "FuncionAgente")
    nombre_fallo, _ = funcion("lab", "FuncionFalloAgente")
    rol = agente["Properties"]["Role"]["Fn::GetAtt"][0]
    invocables = []
    for pol in recursos("lab", "AWS::IAM::Policy").values():
        if {"Ref": rol} in pol["Properties"]["Roles"]:
            for d in pol["Properties"]["PolicyDocument"]["Statement"]:
                if "lambda:InvokeFunction" in (d["Action"] if isinstance(d["Action"], list) else [d["Action"]]):
                    invocables += d["Resource"] if isinstance(d["Resource"], list) else [d["Resource"]]
    destino = [r for r in invocables if nombre_fallo in json.dumps(r)]
    assert destino, "the agent's role must be able to invoke its on-failure destination"


def test_sin_pedirla_no_hay_falla_forzada():
    for perfil in ("lab", "prod"):
        variables = funcion(perfil, "FuncionAgente")[1]["Properties"]["Environment"]["Variables"]
        assert "S19_FORZAR_FALLO" not in variables and "S19_PERFIL" not in variables


@pytest.mark.parametrize("falla", ["timeout", "crash"])
def test_la_falla_forzada_se_sintetiza_solo_en_lab(falla):
    variables = funcion("lab", "FuncionAgente", falla)[1]["Properties"]["Environment"]["Variables"]
    assert (variables["S19_FORZAR_FALLO"], variables["S19_PERFIL"]) == (falla, "lab")
    r = _sintetizar("prod", S19_FORZAR_FALLO=falla)
    assert r.returncode != 0 and "only in the lab profile" in r.stderr


def test_una_falla_forzada_desconocida_detiene_la_sintesis():
    r = _sintetizar("lab", S19_FORZAR_FALLO="borrar")
    assert r.returncode != 0 and "unknown S19_FORZAR_FALLO" in r.stderr


# H2 (week 20, activity 6; ADR 0008): the agent reaches its Knowledge Base, and only that one

def _acciones_del_rol(perfil: str, prefijo: str) -> list[dict]:
    _, f = funcion(perfil, prefijo)
    rol = f["Properties"]["Role"]["Fn::GetAtt"][0]
    return [d for p in recursos(perfil, "AWS::IAM::Policy").values() if {"Ref": rol} in p["Properties"]["Roles"]
            for d in p["Properties"]["PolicyDocument"]["Statement"]]


@pytest.mark.parametrize("perfil", ["lab", "prod"])
def test_el_agente_recibe_su_kb_y_el_numero_de_resultados_del_perfil(perfil):
    variables = funcion(perfil, "FuncionAgente")[1]["Properties"]["Environment"]["Variables"]
    assert variables["KB_RESULTADOS"] == str(PERFILES[perfil]["kb"]["resultados"])
    assert "Fn::ImportValue" in json.dumps(variables["KB_ID"]) and "KbLegado" in json.dumps(variables["KB_ID"])


def test_el_agente_solo_puede_recuperar_de_su_kb():
    recuperar = [d for d in _acciones_del_rol("lab", "FuncionAgente")
                 if "bedrock:Retrieve" in (d["Action"] if isinstance(d["Action"], list) else [d["Action"]])]
    assert len(recuperar) == 1
    (d,) = recuperar
    assert d["Action"] == "bedrock:Retrieve" and d["Effect"] == "Allow"
    assert "Fn::ImportValue" in json.dumps(d["Resource"]) and "KbLegado" in json.dumps(d["Resource"])
    assert "*" not in json.dumps(d["Resource"])
    for prefijo in ("FuncionConsultas", "FuncionFalloAgente"):
        assert not [x for x in _acciones_del_rol("lab", prefijo) if "bedrock:Retrieve" in json.dumps(x["Action"])]
