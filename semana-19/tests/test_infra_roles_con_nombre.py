"""Week 20, activity 6: every IAM role a stack names explicitly is one CloudFormation can read and delete.

The execution role of the CDK bootstrap carries the union of control's execution policies, and their IAM statements
are limited by role name (semana19-computo-*, semana19-kb, ...). A role given a fixed name outside those patterns is
created (CreateRole goes through the boundary statement) but cannot be read or deleted: on 2026-12-04 semana19-computo
failed on iam:GetRole for semana19-aprobacion-sfn (named in #416 for H10) and its rollback on iam:DeleteRole.
Synthesis only ($0, no AWS calls). Needs aws-cdk-lib (spike-iac job).
"""
from __future__ import annotations

import fnmatch
import json
import os
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import pytest

S19 = Path(__file__).absolute().parents[1]
APP = S19 / "infra" / "cdk" / "app.py"
PERFILES = ["lab", "prod"]
ACCIONES = ("iam:GetRole", "iam:DeleteRole")   # what CloudFormation calls on every role it creates and deletes
DESPLEGADA_POR_EL_ADMIN = "semana19-control"   # aws cloudformation deploy with the admin profile, not the bootstrap role


@lru_cache(maxsize=None)
def plantillas(perfil: str) -> dict[str, dict]:
    salida = Path(tempfile.mkdtemp(prefix=f"s19-roles-{perfil}-"))
    entorno = {k: v for k, v in os.environ.items() if k != "S19_FORZAR_FALLO"}
    entorno.update({"PERFIL": perfil, "CDK_OUTDIR": str(salida), "COMPUTO": "1"})
    r = subprocess.run([sys.executable, str(APP)], env=entorno, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    return {p.name.removesuffix(".template.json"): json.loads(p.read_text(encoding="utf-8"))
            for p in salida.glob("*.template.json")}


def _texto(valor) -> str:
    """An ARN as a pattern: the parts CloudFormation resolves (partition, account) become *."""
    if isinstance(valor, str):
        return valor
    if isinstance(valor, dict) and "Fn::Join" in valor:
        separador, partes = valor["Fn::Join"]
        return separador.join(_texto(p) for p in partes)
    return "*"


def _lista(valor) -> list:
    return valor if isinstance(valor, list) else [valor]


def permisos_de_roles(control: dict) -> dict[str, list[str]]:
    """Per IAM action, the role-name patterns the execution policies allow it on. A statement with a condition does
    not count: RolesConLimite covers role/semana19-* only with iam:PermissionsBoundary, a key that GetRole and
    DeleteRole requests do not carry, so it never allows them (the failure of 2026-12-04)."""
    patrones: dict[str, list[str]] = {a: [] for a in ACCIONES}
    for recurso in control["Resources"].values():
        if recurso["Type"] != "AWS::IAM::ManagedPolicy":
            continue
        for d in recurso["Properties"]["PolicyDocument"]["Statement"]:
            if d.get("Effect") != "Allow" or "Condition" in d:
                continue
            roles = [_texto(r).split(":role/", 1)[1] for r in _lista(d.get("Resource")) if ":role/" in _texto(r)]
            for accion in set(_lista(d.get("Action"))) & set(ACCIONES):
                patrones[accion] += roles
    return patrones


def roles_con_nombre(pilas: dict[str, dict]) -> list[tuple[str, str]]:
    return [(pila, r["Properties"]["RoleName"]) for pila, t in sorted(pilas.items()) if pila != DESPLEGADA_POR_EL_ADMIN
            for r in t["Resources"].values()
            if r["Type"] == "AWS::IAM::Role" and isinstance(r["Properties"].get("RoleName"), str)]


@pytest.mark.parametrize("perfil", PERFILES)
def test_cloudformation_puede_leer_y_borrar_cada_rol_con_nombre(perfil):
    pilas = plantillas(perfil)
    patrones = permisos_de_roles(pilas[DESPLEGADA_POR_EL_ADMIN])
    nombrados = roles_con_nombre(pilas)
    assert ("semana19-computo", "semana19-aprobacion-sfn") in nombrados and ("semana19-datos", "semana19-kb") in nombrados
    faltan = [(pila, rol, accion) for pila, rol in nombrados for accion in ACCIONES
              if not any(fnmatch.fnmatchcase(rol, p) for p in patrones[accion])]
    assert not faltan, faltan


def test_la_prueba_detecta_un_rol_con_nombre_fuera_de_los_patrones():
    """The check itself: a role named outside every pattern is reported, one inside is not."""
    control = {"Resources": {"P": {"Type": "AWS::IAM::ManagedPolicy", "Properties": {"PolicyDocument": {"Statement": [
        {"Effect": "Allow", "Action": list(ACCIONES),
         "Resource": [{"Fn::Join": ["", ["arn:", {"Ref": "AWS::Partition"}, ":iam::", {"Ref": "AWS::AccountId"},
                                         ":role/semana19-computo-*"]]}]},
        {"Effect": "Allow", "Action": ["iam:GetRole", "iam:DeleteRole"], "Resource": ["arn:aws:iam::*:role/semana19-*"],
         "Condition": {"StringEquals": {"iam:PermissionsBoundary": "arn:aws:iam::*:policy/limite"}}},
        {"Effect": "Deny", "Action": ["iam:GetRole"], "Resource": ["arn:aws:iam::*:role/otro"]}]}}}}}
    patrones = permisos_de_roles(control)
    assert patrones["iam:GetRole"] == ["semana19-computo-*"]   # neither the boundary-conditioned Allow nor a Deny
    assert any(fnmatch.fnmatchcase("semana19-computo-FuncionX", p) for p in patrones["iam:DeleteRole"])
    assert not any(fnmatch.fnmatchcase("semana19-aprobacion-sfn", p) for p in patrones["iam:DeleteRole"])
