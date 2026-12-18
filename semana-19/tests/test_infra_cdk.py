"""Week 19, activity 3: tests of the foundation stacks. Synthesis only ($0, no AWS calls).

Needs aws-cdk-lib: it runs in the spike-iac job (requirements pinned in semana-19/spike/cdk/requirements.txt), and
sin-aws ignores this file. Set S19_REGENERAR=1 to rewrite the snapshot after an intended change.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
APP = S19 / "infra" / "cdk" / "app.py"
SNAPSHOT = Path(__file__).resolve().parent / "snapshots" / "infra_lab.json"
sys.path.insert(0, str(S19 / "infra" / "cdk"))
from excepciones import EXCEPCIONES  # noqa: E402

PERFILES = ["lab", "prod"]
CONTROL, BASE, DATOS = "semana19-control", "semana19-base", "semana19-datos"
ARN_LIMITE = "policy/semana19-limite"


@lru_cache(maxsize=None)
def sintetizar(perfil: str) -> dict:
    salida = Path(tempfile.mkdtemp(prefix=f"s19-{perfil}-"))
    entorno = {**os.environ, "PERFIL": perfil, "CDK_OUTDIR": str(salida)}
    r = subprocess.run([sys.executable, str(APP)], env=entorno, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    plantillas = {n: json.loads((salida / f"{n}.template.json").read_text(encoding="utf-8")) for n in (CONTROL, BASE, DATOS)}
    informes = {n: list(csv.DictReader((salida / f"AwsSolutions--{n}-NagReport.csv").open(encoding="utf-8")))
                for n in (CONTROL, BASE, DATOS)}
    return {"plantillas": plantillas, "nag": informes}


def texto(x) -> str:
    """Rendered value as text; intrinsic functions become readable placeholders."""
    if isinstance(x, str):
        return x
    if isinstance(x, list):
        return "".join(texto(v) for v in x)
    if isinstance(x, dict):
        if "Ref" in x:
            return "{" + str(x["Ref"]) + "}"
        if "Fn::Join" in x:
            sep, partes = x["Fn::Join"]
            return sep.join(texto(v) for v in partes)
        if "Fn::Sub" in x:
            return texto(x["Fn::Sub"] if isinstance(x["Fn::Sub"], str) else x["Fn::Sub"][0])
        return json.dumps(x, sort_keys=True)
    return str(x)


def declaraciones(plantilla: dict):
    """Yields (logical id, type, statement) for every statement in IAM and KMS documents."""
    for lid, r in plantilla["Resources"].items():
        tipo, p = r["Type"], r.get("Properties", {})
        documentos = []
        if tipo in ("AWS::IAM::Policy", "AWS::IAM::ManagedPolicy"):
            documentos.append(p.get("PolicyDocument"))
        if tipo == "AWS::IAM::Role":
            documentos += [x.get("PolicyDocument") for x in p.get("Policies", [])]
        if tipo == "AWS::KMS::Key":
            documentos.append(p.get("KeyPolicy"))
        for d in documentos:
            for st in (d or {}).get("Statement", []):
                yield lid, tipo, st


def recursos(plantilla: dict, tipo: str):
    return {lid: r for lid, r in plantilla["Resources"].items() if r["Type"] == tipo}


def de_control(perfil):
    return sintetizar(perfil)["plantillas"][CONTROL]


def de_base(perfil):
    return sintetizar(perfil)["plantillas"][BASE]


# ---------------------------------------------------------------- synthesis and cdk-nag


@pytest.mark.parametrize("perfil", PERFILES)
def test_los_tres_stacks_sintetizan_en_cada_perfil(perfil):
    s = sintetizar(perfil)
    assert set(s["plantillas"]) == {CONTROL, BASE, DATOS}


@pytest.mark.parametrize("perfil", PERFILES)
def test_cdk_nag_sin_hallazgos_sin_suprimir(perfil):
    for stack, informe in sintetizar(perfil)["nag"].items():
        no_cumplen = [r for r in informe if r["Compliance"] == "Non-Compliant"]
        assert no_cumplen == [], f"{stack}: {len(no_cumplen)} unsuppressed"


@pytest.mark.parametrize("perfil", PERFILES)
def test_cada_supresion_de_cdk_nag_tiene_razon(perfil):
    for n, pl in sintetizar(perfil)["plantillas"].items():
        for lid, r in pl["Resources"].items():
            reglas = (r.get("Metadata", {}).get("cdk_nag", {}) or {}).get("rules_to_suppress", [])
            for regla in reglas:
                assert regla.get("reason", "").strip(), f"{n}/{lid} {regla.get('id')} has no reason"


@pytest.mark.parametrize("perfil", PERFILES)
def test_checkov_sin_fallos_con_omisiones_con_razon(perfil):
    for n, pl in sintetizar(perfil)["plantillas"].items():
        for lid, r in pl["Resources"].items():
            for omision in (r.get("Metadata", {}).get("checkov", {}) or {}).get("skip", []):
                assert omision.get("comment", "").strip(), f"{n}/{lid} {omision.get('id')} has no comment"


# ---------------------------------------------------------------- identity and boundary


@pytest.mark.parametrize("perfil", PERFILES)
def test_todo_rol_creado_por_los_stacks_tiene_el_limite(perfil):
    for n, pl in sintetizar(perfil)["plantillas"].items():
        for lid, r in recursos(pl, "AWS::IAM::Role").items():
            limite = texto(r["Properties"].get("PermissionsBoundary", ""))
            esperado = ARN_LIMITE
            assert esperado in limite, f"{n}/{lid} lacks the permissions boundary it needs"


@pytest.mark.parametrize("perfil", PERFILES)
def test_no_hay_rol_sin_limite_aunque_lo_genere_cdk(perfil):
    # Custom resource roles are CfnRole too; the aspect reaches them. Count must match the role count.
    for pl in sintetizar(perfil)["plantillas"].values():
        roles = recursos(pl, "AWS::IAM::Role")
        con_limite = [lid for lid, r in roles.items() if "PermissionsBoundary" in r["Properties"]]
        assert len(con_limite) == len(roles)


@pytest.mark.parametrize("perfil", PERFILES)
def test_en_control_cada_rol_espera_a_que_exista_su_limite(perfil):
    # Week 20, activity 9, 2026-12-09: the boundary goes in as a built ARN, not a Ref, so CloudFormation saw no
    # dependency and created RolPronostico before the policy: 404 "semana19-limite does not exist", control rolled back.
    control = de_control(perfil)
    politica = [lid for lid, r in recursos(control, "AWS::IAM::ManagedPolicy").items()
                if r["Properties"].get("ManagedPolicyName") == "semana19-limite"]
    assert len(politica) == 1
    roles = recursos(control, "AWS::IAM::Role")
    assert roles
    sin_esperar = [lid for lid, r in roles.items() if politica[0] not in r.get("DependsOn", [])]
    assert not sin_esperar, f"roles created before semana19-limite exists: {sin_esperar}"


@pytest.mark.parametrize("perfil", PERFILES)
def test_despliegue_crea_roles_solo_con_limite(perfil):
    pl = de_control(perfil)
    crear = [st for lid, _, st in declaraciones(pl) if "iam:CreateRole" in json.dumps(st.get("Action", []))]
    assert crear, "no statement allows creating roles"
    for st in crear:
        assert st.get("Effect") == "Allow"
        assert "iam:PermissionsBoundary" in json.dumps(st.get("Condition", {}))


@pytest.mark.parametrize("perfil", PERFILES)
def test_despliegue_no_quita_ni_cambia_el_limite(perfil):
    deny = [st for _, _, st in declaraciones(de_control(perfil)) if st.get("Effect") == "Deny"]
    acciones = " ".join(texto(st.get("Action", "")) for st in deny)
    assert "iam:DeleteRolePermissionsBoundary" in acciones and "iam:PutRolePermissionsBoundary" in acciones


# ---------------------------------------------------------------- encryption and logs


@pytest.mark.parametrize("perfil", PERFILES)
def test_todos_los_grupos_de_logs_usan_la_llave_y_tienen_retencion(perfil):
    for n, pl in sintetizar(perfil)["plantillas"].items():
        for lid, r in recursos(pl, "AWS::Logs::LogGroup").items():
            assert "KmsKeyId" in r["Properties"], f"{n}/{lid} has no key"
            assert r["Properties"].get("RetentionInDays"), f"{n}/{lid} has no retention"


@pytest.mark.parametrize("perfil", PERFILES)
def test_llave_tiene_rotacion_y_alias(perfil):
    llaves = recursos(de_base(perfil), "AWS::KMS::Key")
    assert len(llaves) == 1
    (r,) = llaves.values()
    assert r["Properties"]["EnableKeyRotation"] is True
    assert r["Properties"]["PendingWindowInDays"] == {"lab": 7, "prod": 30}[perfil]


@pytest.mark.parametrize("perfil", PERFILES)
def test_politica_de_llave_sin_principal_comodin(perfil):
    for lid, tipo, st in declaraciones(de_base(perfil)):
        if tipo == "AWS::KMS::Key" and st.get("Principal") in ("*", {"AWS": "*"}):
            assert st.get("Condition"), f"{lid} Principal * without a condition"


@pytest.mark.parametrize("perfil", PERFILES)
def test_roles_de_llave_con_nombre_y_servicio_con_contexto(perfil):
    st = {s.get("Sid"): s for _, _, s in declaraciones(de_base(perfil))}
    assert "RolesConNombre" in st and "LogsDelProyectoConLaLlave" in st
    assert "EncryptionContext" in json.dumps(st["LogsDelProyectoConLaLlave"].get("Condition", {}))


# ---------------------------------------------------------------- network


@pytest.mark.parametrize("perfil", PERFILES)
def test_ninguna_regla_de_entrada_admite_internet_ni_cidr_abierto(perfil):
    """Every inbound rule (inline or standalone) names a security group as its source. No CIDR at all: a rule with
    0.0.0.0/0, ::/0 or any other CIDR fails here, and so does a rule with no source."""
    for n, pl in sintetizar(perfil)["plantillas"].items():
        reglas = []
        for lid, r in recursos(pl, "AWS::EC2::SecurityGroup").items():
            reglas += [(f"{n}/{lid}", x) for x in r["Properties"].get("SecurityGroupIngress", [])]
        reglas += [(f"{n}/{lid}", r["Properties"]) for lid, r in recursos(pl, "AWS::EC2::SecurityGroupIngress").items()]
        for origen, regla in reglas:
            assert "CidrIp" not in regla and "CidrIpv6" not in regla and "PrefixListIds" not in regla, origen
            assert regla.get("SourceSecurityGroupId") is not None, origen
            assert regla.get("CidrIp") != "0.0.0.0/0" and regla.get("CidrIpv6") != "::/0", origen


@pytest.mark.parametrize("perfil", PERFILES)
def test_sin_nat_sin_internet_gateway_ni_subredes_publicas(perfil):
    pl = de_base(perfil)
    assert recursos(pl, "AWS::EC2::NatGateway") == {}
    assert recursos(pl, "AWS::EC2::InternetGateway") == {}
    assert recursos(pl, "AWS::EC2::EgressOnlyInternetGateway") == {}
    for lid, r in recursos(pl, "AWS::EC2::Subnet").items():
        assert r["Properties"].get("MapPublicIpOnLaunch") in (None, False), f"{lid} pública"


@pytest.mark.parametrize("perfil", PERFILES)
def test_dos_subredes_privadas_por_lo_menos(perfil):
    subredes = recursos(de_base(perfil), "AWS::EC2::Subnet")
    assert len(subredes) >= 2


@pytest.mark.parametrize("perfil", PERFILES)
def test_endpoints_son_exactamente_los_del_adr_0005(perfil):
    pl = de_base(perfil)
    interfaz = {}
    gateway = {}
    for lid, r in recursos(pl, "AWS::EC2::VPCEndpoint").items():
        p = r["Properties"]
        servicio = texto(p["ServiceName"]).split(".")[-1]
        if p["VpcEndpointType"] == "Interface":
            interfaz[servicio] = p
        else:
            gateway[servicio] = p
    assert set(interfaz) == {"logs", "states"}
    assert set(gateway) == {"s3"}
    for servicio, p in interfaz.items():
        assert p["PrivateDnsEnabled"] is True
        assert len(p["SubnetIds"]) == {"lab": 1, "prod": 3}[perfil], f"{servicio} in too many or too few AZs"


@pytest.mark.parametrize("perfil", PERFILES)
def test_endpoints_limitados_a_la_cuenta(perfil):
    for lid, r in recursos(de_base(perfil), "AWS::EC2::VPCEndpoint").items():
        assert "aws:PrincipalAccount" in json.dumps(r["Properties"]["PolicyDocument"]), lid


@pytest.mark.parametrize("perfil", PERFILES)
def test_h12_el_endpoint_de_s3_solo_llega_a_buckets_de_la_cuenta(perfil):
    """Week 21, activity 7 (H12, T9.2b): the gateway endpoint limits the bucket owner too, so a compromised VPC
    function cannot copy data to another account's bucket even if its role allowed it. No AWS-owned bucket is
    needed through it: no VPC function backs a custom resource (test_infra_cifrado.py)."""
    (s3,) = [r for r in recursos(de_base(perfil), "AWS::EC2::VPCEndpoint").values()
             if r["Properties"]["VpcEndpointType"] == "Gateway"]
    (declaracion,) = s3["Properties"]["PolicyDocument"]["Statement"]
    assert declaracion["Effect"] == "Allow"
    assert texto(s3["Properties"]["ServiceName"]).endswith(".s3")
    for interfaz in recursos(de_base(perfil), "AWS::EC2::VPCEndpoint").values():
        if interfaz["Properties"]["VpcEndpointType"] == "Interface":
            assert "aws:ResourceAccount" not in json.dumps(interfaz["Properties"]["PolicyDocument"])
    assert declaracion["Condition"] == {"StringEquals": {"aws:PrincipalAccount": {"Ref": "AWS::AccountId"},
                                                         "aws:ResourceAccount": {"Ref": "AWS::AccountId"}}}


@pytest.mark.parametrize("perfil", PERFILES)
def test_grupo_de_endpoints_solo_acepta_443_desde_la_lambda(perfil):
    pl = de_base(perfil)
    sgs = recursos(pl, "AWS::EC2::SecurityGroup")
    endpoints = [lid for lid in sgs if "SgEndpoints" in lid]
    herramientas = [lid for lid in sgs if "SgHerramientas" in lid]
    assert herramientas and endpoints
    # Cross-group rules are separate AWS::EC2::SecurityGroupIngress resources in CDK's output.
    reglas = [r["Properties"] for r in recursos(pl, "AWS::EC2::SecurityGroupIngress").values()]
    reglas += [r for r in sgs[endpoints[0]]["Properties"].get("SecurityGroupIngress", [])]
    assert reglas, "the endpoints group has no ingress rule"
    assert all(r["FromPort"] == 443 and r["ToPort"] == 443 for r in reglas)
    assert all(r.get("IpProtocol") == "tcp" for r in reglas)
    assert any(herramientas[0] in texto(r.get("SourceSecurityGroupId", "")) for r in reglas)


@pytest.mark.parametrize("perfil", PERFILES)
def test_flow_logs_con_retencion_del_perfil(perfil):
    pl = de_base(perfil)
    flujos = recursos(pl, "AWS::EC2::FlowLog")
    assert len(flujos) == 1
    grupo = [r for r in recursos(pl, "AWS::Logs::LogGroup").values()
             if "flowlogs" in texto(r["Properties"].get("LogGroupName", ""))]
    assert grupo and grupo[0]["Properties"]["RetentionInDays"] == {"lab": 1, "prod": 365}[perfil]


# ---------------------------------------------------------------- spend controls


@pytest.mark.parametrize("perfil", PERFILES)
def test_accion_del_presupuesto_congela_al_100_por_ciento(perfil):
    pl = de_control(perfil)
    (accion,) = recursos(pl, "AWS::Budgets::BudgetsAction").values()
    p = accion["Properties"]
    assert p["ActionType"] == "APPLY_IAM_POLICY"
    assert p["ActionThreshold"] == {"Type": "PERCENTAGE", "Value": 100}
    roles = json.dumps(p["Definition"]["IamActionDefinition"]["Roles"])
    assert "semana19-despliegue" in roles
    assert "cdk-s19-deploy-role-" in roles and "cdk-s19-cfn-exec-role-" in roles
    assert "Fn::If" in roles and "HayBootstrap" in roles


@pytest.mark.parametrize("perfil", PERFILES)
def test_bootstrap_creado_es_parametro_y_por_omision_es_false(perfil):
    pl = de_control(perfil)
    p = pl["Parameters"]["BootstrapCreado"]
    assert p["Default"] == "false" and set(p["AllowedValues"]) == {"true", "false"}


@pytest.mark.parametrize("perfil", PERFILES)
def test_presupuesto_con_tres_alertas(perfil):
    (presupuesto,) = recursos(de_control(perfil), "AWS::Budgets::Budget").values()
    avisos = presupuesto["Properties"]["NotificationsWithSubscribers"]
    tipos = sorted((a["Notification"]["NotificationType"], a["Notification"]["Threshold"]) for a in avisos)
    assert tipos == [("ACTUAL", 50), ("ACTUAL", 100), ("FORECASTED", 100)]


@pytest.mark.parametrize("perfil", PERFILES)
def test_presupuesto_mensual_de_50_usd(perfil):
    """Manuel's cap for week 19 is USD 10 per week (2026-11-18). AWS Budgets has no weekly period, so the limit is
    monthly: USD 50, his choice (above the weekly cap's 42.86 per month)."""
    (presupuesto,) = recursos(de_control(perfil), "AWS::Budgets::Budget").values()
    datos = presupuesto["Properties"]["Budget"]
    assert datos["TimeUnit"] == "MONTHLY" and datos["BudgetType"] == "COST"
    assert float(datos["BudgetLimit"]["Amount"]) == 50.0 and datos["BudgetLimit"]["Unit"] == "USD"


@pytest.mark.parametrize("perfil", PERFILES)
def test_la_congelacion_no_bloquea_borrar(perfil):
    congelacion = [st for _, _, st in declaraciones(de_control(perfil))
                   if st.get("Sid") == "NoCrearNiActualizarMientrasEsteActiva"]
    assert len(congelacion) == 1 and congelacion[0]["Effect"] == "Deny"
    acciones = [a for st in congelacion for a in (st["Action"] if isinstance(st["Action"], list) else [st["Action"]])]
    assert acciones, "the freeze has no actions"
    prohibidas = re.compile(r"(Delete|Remove|Detach|Terminate|Revoke|Schedule|Cancel|Disable)", re.IGNORECASE)
    assert not [a for a in acciones if prohibidas.search(a)], "the freeze blocks deletion"
    verbos = re.compile(r"^[a-z0-9-]+:(Create|Update|Put|Attach|Modify|Associate|Authorize|Enable|TagResource|Execute)")
    assert all(verbos.search(a) for a in acciones), [a for a in acciones if not verbos.search(a)]


@pytest.mark.parametrize("perfil", PERFILES)
def test_sin_monitor_de_anomalias_hasta_confirmar_su_precio(perfil):
    # Cost Anomaly Detection price is N (not in the Price List, not on the official page): not in the stack.
    assert recursos(de_control(perfil), "AWS::CE::AnomalyMonitor") == {}
    assert recursos(de_control(perfil), "AWS::CE::AnomalySubscription") == {}


# ---------------------------------------------------------------- wildcards and naming


def _plantilla_computo(perfil: str, pila: str = "semana19-computo", trazas: str = "off") -> dict:
    """The compute stack (COMPUTO=1) is scanned too: its wildcards are in the same register. So is the judge's
    stack semana19-eval (activity 8), synthesized with it. `trazas` is TRAZAS_OTLP (week 20, activity 7)."""
    salida = Path(tempfile.mkdtemp(prefix=f"s19-computo-{perfil}-"))
    entorno = {**os.environ, "PERFIL": perfil, "CDK_OUTDIR": str(salida), "COMPUTO": "1", "TRAZAS_OTLP": trazas}
    r = subprocess.run([sys.executable, str(APP)], env=entorno, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads((salida / f"{pila}.template.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("perfil", PERFILES)
def test_comodines_coinciden_con_el_registro(perfil):
    usados = set()
    # Week 20, activity 7: the compute stack with TRAZAS_OTLP=on too, so TrazasAXRay is checked where it exists.
    plantillas = list(sintetizar(perfil)["plantillas"].values()) + [_plantilla_computo(perfil),
                                                                    _plantilla_computo(perfil, trazas="on"),
                                                                    _plantilla_computo(perfil, "semana19-eval")]
    for pl in plantillas:
        for _, _, st in declaraciones(pl):
            if "*" in texto(st.get("Action", "")) or "*" in texto(st.get("Resource", "")):
                usados.add(st.get("Sid", "-"))
    assert usados == set(EXCEPCIONES), (
        f"unregistered: {sorted(usados - set(EXCEPCIONES))}; stale: {sorted(set(EXCEPCIONES) - usados)}")


@pytest.mark.parametrize("perfil", PERFILES)
def test_no_hay_cuenta_ni_correo_en_las_plantillas(perfil):
    for n, pl in sintetizar(perfil)["plantillas"].items():
        texto_pl = json.dumps(pl)
        assert not re.search(r"\b\d{12}\b", texto_pl), f"{n} contains a 12-digit number"
        assert "000000000000" not in texto_pl
        assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", texto_pl), f"{n} contains an email"


@pytest.mark.parametrize("perfil", PERFILES)
def test_control_sin_assets_ni_version_de_bootstrap(perfil):
    pl = de_control(perfil)
    assert set(pl.get("Parameters", {})) == {"CorreoAlerta", "BootstrapCreado", "UmbralGastoHoraUsd"}


# ---------------------------------------------------------------- dashboard and alarms (week 20, activity 8; ADR 0020)

import tablero as T  # noqa: E402  (infra/cdk is on sys.path above)


def _uno(pl: dict, tipo: str) -> tuple[str, dict]:
    (par,) = recursos(pl, tipo).items()
    return par


@pytest.mark.parametrize("perfil", PERFILES)
def test_control_tiene_una_llave_propia_para_las_alertas_con_rotacion(perfil):
    pl = de_control(perfil)
    _, llave = _uno(pl, "AWS::KMS::Key")
    assert llave["Properties"]["EnableKeyRotation"] is True
    assert llave["Properties"]["PendingWindowInDays"] == {"lab": 7, "prod": 30}[perfil]
    assert llave["Properties"]["Description"].startswith("Week 19")   # inventario.py finds it once pending deletion
    (alias,) = recursos(pl, "AWS::KMS::Alias").values()
    assert alias["Properties"]["AliasName"] == T.ALIAS_LLAVE == "alias/semana19-alertas"


@pytest.mark.parametrize("perfil", PERFILES)
def test_la_llave_de_alertas_solo_la_usa_cloudwatch_de_esta_cuenta(perfil):
    """CloudWatch cannot publish to a topic under alias/aws/sns (ADR 0020 §4): the key policy grants it, narrowed."""
    st = [s for _, tipo, s in declaraciones(de_control(perfil)) if tipo == "AWS::KMS::Key"]
    assert all(s.get("Principal") not in ("*", {"AWS": "*"}) for s in st)
    (cw,) = [s for s in st if s.get("Principal") == {"Service": "cloudwatch.amazonaws.com"}]
    assert sorted(cw["Action"]) == ["kms:Decrypt", "kms:GenerateDataKey*"]
    assert texto(cw["Condition"]["StringEquals"]["aws:SourceAccount"]) == "{AWS::AccountId}"
    assert texto(cw["Condition"]["ArnLike"]["aws:SourceArn"]).endswith(":alarm:semana19-*")


@pytest.mark.parametrize("perfil", PERFILES)
def test_el_tema_de_alertas_esta_cifrado_con_esa_llave_y_exige_tls(perfil):
    pl = de_control(perfil)
    lid_llave, _ = _uno(pl, "AWS::KMS::Key")
    _, tema = _uno(pl, "AWS::SNS::Topic")
    assert tema["Properties"]["TopicName"] == T.TEMA
    assert tema["Properties"]["KmsMasterKeyId"] == {"Fn::GetAtt": [lid_llave, "Arn"]}
    (politica,) = recursos(pl, "AWS::SNS::TopicPolicy").values()
    st = politica["Properties"]["PolicyDocument"]["Statement"]
    assert any(s["Effect"] == "Deny" and s["Condition"] == {"Bool": {"aws:SecureTransport": "false"}} for s in st)
    (publica,) = [s for s in st if s["Effect"] == "Allow"]
    assert publica["Principal"] == {"Service": "cloudwatch.amazonaws.com"} and publica["Action"] == "sns:Publish"
    assert texto(publica["Condition"]["StringEquals"]["aws:SourceAccount"]) == "{AWS::AccountId}"
    assert texto(publica["Condition"]["ArnLike"]["aws:SourceArn"]).endswith(":alarm:semana19-*")


@pytest.mark.parametrize("perfil", PERFILES)
def test_la_suscripcion_va_al_correo_del_parametro(perfil):
    _, sub = _uno(de_control(perfil), "AWS::SNS::Subscription")
    assert sub["Properties"]["Protocol"] == "email"
    assert sub["Properties"]["Endpoint"] == {"Ref": "CorreoAlerta"}


@pytest.mark.parametrize("perfil", PERFILES)
def test_las_cuatro_alarmas_avisan_al_tema_y_suman_a_lo_mas_10_metricas(perfil):
    pl = de_control(perfil)
    lid_tema, _ = _uno(pl, "AWS::SNS::Topic")
    alarmas = {r["Properties"]["AlarmName"]: r["Properties"] for r in recursos(pl, "AWS::CloudWatch::Alarm").values()}
    assert set(alarmas) == set(T.ALARMAS)
    for a in alarmas.values():
        assert a["AlarmActions"] == a["OKActions"] == [{"Ref": lid_tema}]
    assert sum(T.metricas_de_alarma(a) for a in alarmas.values()) <= T.ALARMAS_GRATIS
    assert alarmas[T.ALARMA_GASTO_HORA]["Threshold"] == {"Ref": "UmbralGastoHoraUsd"}


@pytest.mark.parametrize("presupuesto", ["semana17", "techo_semana20"])
def test_el_umbral_por_consulta_sigue_al_presupuesto_del_despliegue(presupuesto):
    salida = Path(tempfile.mkdtemp(prefix=f"s19-umbral-{presupuesto}-"))
    entorno = {**os.environ, "PERFIL": "lab", "CDK_OUTDIR": str(salida), "PRESUPUESTO_TAREA": presupuesto}
    r = subprocess.run([sys.executable, str(APP)], env=entorno, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    pl = json.loads((salida / f"{CONTROL}.template.json").read_text(encoding="utf-8"))
    (costo,) = [x["Properties"] for x in recursos(pl, "AWS::CloudWatch::Alarm").values()
                if x["Properties"]["AlarmName"] == T.ALARMA_COSTO]
    from agente import perillas
    assert costo["Threshold"] == perillas.tope_de_la_tarea(presupuesto)["usd"]


@pytest.mark.parametrize("perfil", PERFILES)
def test_el_umbral_por_hora_es_un_parametro_positivo_de_1_usd(perfil):
    p = de_control(perfil)["Parameters"]["UmbralGastoHoraUsd"]
    assert (p["Type"], p["Default"], p["MinValue"]) == ("Number", T.UMBRAL_GASTO_HORA_USD, 0.01)


@pytest.mark.parametrize("perfil", PERFILES)
def test_el_tablero_nombra_las_alarmas_y_metricas_del_codigo(perfil):
    _, tablero = _uno(de_control(perfil), "AWS::CloudWatch::Dashboard")
    assert tablero["Properties"]["DashboardName"] == T.TABLERO
    cuerpo = texto(tablero["Properties"]["DashboardBody"])
    for nombre in T.ALARMAS:
        assert f":alarm:{nombre}" in cuerpo
    for nombre in ("CostoUSD", "TokensCacheLectura", "LatenciaMs", "Respondida", "InvocationThrottles"):
        assert f'"{nombre}"' in cuerpo


# ---------------------------------------------------------------- profiles


def test_prod_cambia_solo_lo_que_dice_el_perfil():
    lab, prod = de_base("lab"), de_base("prod")
    llave_lab = next(iter(recursos(lab, "AWS::KMS::Key").values()))
    llave_prod = next(iter(recursos(prod, "AWS::KMS::Key").values()))
    assert llave_lab["DeletionPolicy"] == "Delete" and llave_prod["DeletionPolicy"] == "Retain"
    assert llave_lab["Properties"]["PendingWindowInDays"] == 7
    assert llave_prod["Properties"]["PendingWindowInDays"] == 30


# ---------------------------------------------------------------- snapshot


def _instantanea() -> dict:
    s = sintetizar("lab")["plantillas"]
    salida = {}
    for n, pl in s.items():
        salida[n] = sorted([re.sub(r"[0-9A-F]{8}$", "", lid), r["Type"]] for lid, r in pl["Resources"].items())
    return salida


def test_instantanea_del_synth_de_lab():
    actual = _instantanea()
    if os.environ.get("S19_REGENERAR") == "1":
        SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
        SNAPSHOT.write_text(json.dumps(actual, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    esperado = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert actual == esperado


# ---------------------------------------------------------------- scripts (no AWS)

SCRIPTS = S19 / "infra"


def _entorno_falso(tmp_path: Path) -> tuple[dict, Path]:
    """aws and cdk fakes first in PATH. Any call writes a marker and fails, so a passing test proves no call."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    marcas = tmp_path / "marcas"
    for nombre in ("aws", "cdk"):
        f = bin_dir / nombre
        f.write_text(f'#!/usr/bin/env bash\necho "{nombre} $*" >> "{marcas}"\nexit 99\n', encoding="utf-8")
        f.chmod(0o755)
    entorno = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
               "S19_PYTHON": sys.executable, "TMPDIR": str(tmp_path)}
    entorno.pop("ALERTA_EMAIL", None)
    return entorno, marcas


@pytest.mark.parametrize("script", ["desplegar.sh", "destruir.sh"])
def test_scripts_tienen_sintaxis_valida(script):
    r = subprocess.run(["bash", "-n", str(SCRIPTS / script)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("script", ["desplegar.sh", "destruir.sh"])
def test_ningun_echo_imprime_un_arn_con_la_cuenta(script):
    # 2026-11-24: step 2 of desplegar.sh printed the deploy role's ARN, account included. An ARN variable in an echo
    # must go through ${VAR//$CUENTA/<account>}.
    import re
    malas = [l for l in (SCRIPTS / script).read_text(encoding="utf-8").splitlines()
             if l.strip().startswith("echo") and re.search(r"\$\{?(ARN_[A-Z_]+|CUENTA)\}?(?!/)", l)
             and "//$CUENTA/<account>" not in l]
    assert not malas, malas


def test_desplegar_sin_si_no_llama_a_aws(tmp_path):
    entorno, marcas = _entorno_falso(tmp_path)
    r = subprocess.run(["bash", str(SCRIPTS / "desplegar.sh")], env=entorno, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    assert not marcas.exists(), marcas.read_text() if marcas.exists() else ""
    assert "No AWS calls were made" in r.stdout


def test_destruir_sin_si_no_llama_a_aws(tmp_path):
    entorno, marcas = _entorno_falso(tmp_path)
    r = subprocess.run(["bash", str(SCRIPTS / "destruir.sh")], env=entorno, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    assert not marcas.exists()
    assert "No AWS calls were made" in r.stdout


def test_desplegar_si_sin_correo_se_detiene_antes_de_aws(tmp_path):
    entorno, marcas = _entorno_falso(tmp_path)
    r = subprocess.run(["bash", str(SCRIPTS / "desplegar.sh"), "--si"], env=entorno, capture_output=True, text=True)
    assert r.returncode == 2
    assert "ALERTA_EMAIL" in r.stderr
    assert not marcas.exists()


@pytest.mark.parametrize("correo", ["TU_CORREO", "tu-correo-real", "alertas" + chr(64) + "ejemplo",
                                    "alertas " + chr(64) + "ejemplo.invalid", " alertas" + chr(64) + "ejemplo.invalid"])
def test_desplegar_si_con_correo_mal_formado_se_detiene_antes_de_aws(tmp_path, correo):
    """2026-11-21: a placeholder reached Budgets, and the control stack ended in ROLLBACK_FAILED."""
    entorno, marcas = _entorno_falso(tmp_path)
    entorno["ALERTA_EMAIL"] = correo
    r = subprocess.run(["bash", str(SCRIPTS / "desplegar.sh"), "--si"], env=entorno, capture_output=True, text=True)
    assert r.returncode == 2 and "is not shaped like an email address" in r.stderr
    assert correo.strip() not in r.stdout + r.stderr     # the value is never printed
    assert not marcas.exists()


@pytest.mark.parametrize("umbral", ["1; rm -rf /", "uno", "-1", "0"])
def test_desplegar_rechaza_un_umbral_por_hora_que_no_es_un_numero_positivo(tmp_path, umbral):
    """Week 20, activity 8: UMBRAL_GASTO_HORA_USD reaches --parameter-overrides; it is checked before any AWS call."""
    entorno, marcas = _entorno_falso(tmp_path)
    entorno["ALERTA_EMAIL"] = "alertas" + chr(64) + "ejemplo.invalid"
    entorno["UMBRAL_GASTO_HORA_USD"] = umbral
    r = subprocess.run(["bash", str(SCRIPTS / "desplegar.sh"), "--si"], env=entorno, capture_output=True, text=True)
    assert r.returncode == 2 and "UMBRAL_GASTO_HORA_USD" in r.stderr
    assert not marcas.exists()


def test_solo_control_despliega_control_y_bootstrap_y_nada_mas(tmp_path):
    """--solo-control --si: semana19-control and the bootstrap only. The fakes answer OK and record every call."""
    entorno, marcas = _entorno_falso(tmp_path)
    for nombre in ("aws", "cdk"):
        (tmp_path / "bin" / nombre).write_text(
            f'#!/usr/bin/env bash\necho "{nombre} $*" >> "{marcas}"\necho falso\nexit 0\n', encoding="utf-8")
    (tmp_path / "bin" / "cdk").write_text(   # cdk prints the account in its ARNs (seen in the real run of 2026-11-18)
        f'#!/usr/bin/env bash\necho "cdk $*" >> "{marcas}"\necho "Trusted: arn:aws:iam::falso:role/x"\nexit 0\n',
        encoding="utf-8")
    entorno["ALERTA_EMAIL"] = "alertas" + chr(64) + "ejemplo.invalid"  # built, so the repo holds no address
    entorno["UMBRAL_GASTO_HORA_USD"] = "1.50"   # week 20, activity 8: reaches the control's parameters
    registro = S19 / "resultados" / "tiempos_despliegue.jsonl"
    antes = registro.read_bytes() if registro.exists() else None
    try:
        r = subprocess.run(["bash", str(SCRIPTS / "desplegar.sh"), "--solo-control", "--si"], env=entorno,
                           capture_output=True, text=True)
    finally:  # the fake run must not leave timing lines in the repo's log
        if antes is None:
            registro.unlink(missing_ok=True)
        else:
            registro.write_bytes(antes)
    assert r.returncode == 0, r.stderr[-800:]
    llamadas = marcas.read_text().splitlines()
    assert any("cloudformation deploy --stack-name semana19-control" in l for l in llamadas)
    assert any(l.startswith("cdk bootstrap") for l in llamadas)
    assert not any(l.startswith("cdk deploy") or "lambda invoke" in l or "start-ingestion-job" in l for l in llamadas)
    assert any("--s3-bucket falso" in l for l in llamadas if "cloudformation deploy" in l)  # the bootstrap's bucket
    assert all("UmbralGastoHoraUsd=1.50" in l for l in llamadas if "cloudformation deploy" in l)
    assert "arn:aws:iam::<account>:role/x" in r.stdout and "iam::falso" not in r.stdout   # the account never prints


def test_solo_control_sin_correo_conserva_el_del_stack(tmp_path):
    """--solo-control --si without ALERTA_EMAIL, with semana19-control deployed: CorreoAlerta is not overridden, so
    CloudFormation keeps the stack's value; the address is never needed nor printed (2026-11-18)."""
    entorno, marcas = _entorno_falso(tmp_path)
    for nombre in ("aws", "cdk"):
        (tmp_path / "bin" / nombre).write_text(
            f'#!/usr/bin/env bash\necho "{nombre} $*" >> "{marcas}"\necho falso\nexit 0\n', encoding="utf-8")
    entorno.pop("ALERTA_EMAIL", None)
    registro = S19 / "resultados" / "tiempos_despliegue.jsonl"
    antes = registro.read_bytes() if registro.exists() else None
    try:
        r = subprocess.run(["bash", str(SCRIPTS / "desplegar.sh"), "--solo-control", "--si"], env=entorno,
                           capture_output=True, text=True)
    finally:
        if antes is None:
            registro.unlink(missing_ok=True)
        else:
            registro.write_bytes(antes)
    assert r.returncode == 0, r.stderr[-800:]
    (deploy,) = [l for l in marcas.read_text().splitlines() if "cloudformation deploy --stack-name semana19-control" in l]
    assert "CorreoAlerta" not in deploy and "BootstrapCreado=true" in deploy
    assert "keeps its CorreoAlerta" in r.stdout


def test_sin_correo_y_sin_stack_de_control_se_detiene(tmp_path):
    entorno, marcas = _entorno_falso(tmp_path)
    (tmp_path / "bin" / "aws").write_text(f'#!/usr/bin/env bash\necho "aws $*" >> "{marcas}"\nexit 254\n',
                                         encoding="utf-8")
    entorno.pop("ALERTA_EMAIL", None)
    r = subprocess.run(["bash", str(SCRIPTS / "desplegar.sh"), "--solo-control", "--si"], env=entorno,
                       capture_output=True, text=True)
    assert r.returncode == 2 and "ALERTA_EMAIL" in r.stderr
    assert "cloudformation deploy" not in (marcas.read_text() if marcas.exists() else "")


@pytest.mark.parametrize("argumentos, esperado", [(["--solo-control"], "1"), ([], "")])
def test_solo_control_sintetiza_sin_el_paquete_del_agente(tmp_path, argumentos, esperado):
    """2026-12-08: --solo-control stopped at step 0 asking for the agent package, which only semana19-computo uses
    and --solo-control never deploys. A full deploy still needs the real package (no S19_SIN_DEPENDENCIAS)."""
    entorno, marcas = _entorno_falso(tmp_path)
    entorno.pop("S19_SIN_DEPENDENCIAS", None)
    sintesis = tmp_path / "sintesis"
    python = tmp_path / "bin" / "python-cdk"
    python.write_text(f'#!/usr/bin/env bash\necho "S19_SIN_DEPENDENCIAS=${{S19_SIN_DEPENDENCIAS:-}}" >> "{sintesis}"\n',
                      encoding="utf-8")
    python.chmod(0o755)
    entorno["S19_PYTHON"] = str(python)
    r = subprocess.run(["bash", str(SCRIPTS / "desplegar.sh"), *argumentos], env=entorno, capture_output=True,
                       text=True)
    assert r.returncode == 0, r.stderr[-800:]
    lineas = sintesis.read_text().splitlines()   # one line per synth the script runs
    assert lineas and set(lineas) == {f"S19_SIN_DEPENDENCIAS={esperado}"}
    assert not marcas.exists()   # simulation: no AWS call


def test_destruir_documenta_sus_variables_de_entorno():
    """Every ${S19_…} the script reads is listed in its header, as desplegar.sh does (2026-12-08: S19_PYTHON_BOTO was
    read but not listed, and a worktree without .venv stopped the teardown)."""
    texto = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    cabecera = texto[:texto.index("set -euo pipefail")]
    leidas = set(re.findall(r"\$\{(S19_\w+):-", texto))
    assert leidas and all(v in cabecera for v in leidas), sorted(v for v in leidas if v not in cabecera)


def test_argumentos_desconocidos_salen_con_2(tmp_path):
    entorno, marcas = _entorno_falso(tmp_path)
    for script in ("desplegar.sh", "destruir.sh"):
        r = subprocess.run(["bash", str(SCRIPTS / script), "--borrar-todo"], env=entorno, capture_output=True, text=True)
        assert r.returncode == 2
    assert not marcas.exists()


@pytest.mark.parametrize("script", ["desplegar.sh", "destruir.sh", "vaciar_bootstrap.py", "inventario.py", "vaciar_eval.py", "vaciar_datos.py"])
def test_scripts_sin_cuenta_ni_correo_ni_llaves(script):
    texto_script = (SCRIPTS / script).read_text(encoding="utf-8")
    assert not re.search(r"\b\d{12}\b", texto_script)
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", texto_script)
    assert "AKIA" not in texto_script


def test_inventario_permitidos_son_explicitos():
    import importlib.util

    spec = importlib.util.spec_from_file_location("inv", SCRIPTS / "inventario.py")
    inv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inv)
    sin_control = inv.permitidos(False)
    assert set(sin_control) == {"roles_iam", "llaves_pendientes_borrado", "trabajos_lote_terminados"}
    assert sin_control["trabajos_lote_terminados"] is None   # an ended batch job is history (ADR 0016)
    assert sin_control["roles_iam"] == {"semana19-lectura"}
    con_control = inv.permitidos(True)
    assert con_control["stacks_cloudformation"] == {"semana19-control"}
    assert not any("cdktoolkit" in str(v) for v in con_control.values())
    antes = inv.permitidos(True, con_base=True)
    assert antes["stacks_cloudformation"] == {"semana19-control", "semana19-base", "semana19-cdktoolkit"}
    assert antes["vpcs"] is None and antes["lambdas"] is None
    despues = inv.permitidos(True)
    assert "vpcs" not in despues and "semana19-base" not in despues["stacks_cloudformation"]


def test_categoria_vacia_con_subclaves_no_cuenta_como_recurso():
    # RDS returns {"instancias": [], "clusters": []}: empty, must not be reported as a leftover.
    import importlib.util
    spec = importlib.util.spec_from_file_location("inv2", SCRIPTS / "inventario.py")
    inv = importlib.util.module_from_spec(spec); spec.loader.exec_module(inv)
    assert inv.contar({"instancias": [], "clusters": []}) == 0
    assert inv.contar({"instancias": ["x"], "clusters": []}) == 1


def test_scripts_de_infra_son_ejecutables_en_git():
    import subprocess
    for script in ["semana-19/infra/desplegar.sh", "semana-19/infra/destruir.sh"]:
        modo = subprocess.run(["git", "ls-files", "-s", script], capture_output=True, text=True,
                              cwd=S19.parent).stdout.split()[0]
        assert modo == "100755", script
def test_destruir_pasa_al_paso_1b_si_el_cdk_destroy_de_base_queda_en_delete_failed():
    texto = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    assert texto.count("retener_sg_por_defecto") == 3      # the function, and its two callers
    assert 'if cdk destroy semana19-base' in texto and '"$estado" != "DELETE_FAILED"' in texto


def test_destruir_no_pasa_toolkit_a_cdk_destroy_y_usa_python_con_boto():
    texto = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    destroy = [l for l in texto.splitlines() if "cdk destroy" in l]
    assert destroy and not any("--toolkit-stack-name" in l for l in destroy)
    assert "PYTHON_BOTO" in texto and '"$PYTHON_BOTO" "$RAIZ/semana-19/infra/inventario.py"' in texto
    assert '"$PYTHON_BOTO" "$RAIZ/semana-19/infra/vaciar_bootstrap.py"' in texto


def test_vaciar_borra_el_bucket_retenido_despues_de_vaciarlo():
    texto = (SCRIPTS / "vaciar_bootstrap.py").read_text(encoding="utf-8")
    assert "delete_bucket(Bucket=r[\"bucket\"])" in texto


def test_vaciar_no_pagina_operaciones_no_paginables():
    texto = (SCRIPTS / "vaciar_bootstrap.py").read_text(encoding="utf-8")
    assert 'get_paginator("describe_stack_resources")' not in texto


def test_destruir_reintenta_base_en_delete_failed_reteniendo_solo_el_custom_resource():
    texto = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    assert "DELETE_FAILED" in texto and "--retain-resources" in texto
    assert "Custom::VpcRestrictDefaultSG" in texto
    assert "--retain-resources \"$retenidos\"" in texto or "--retain-resources \\\"$retenidos" in texto or "--retain-resources" in texto
def test_llaves_pendientes_se_buscan_por_estado_no_por_alias():
    # CloudFormation removes the alias together with the key: the search must not depend on it.
    texto = (SCRIPTS / "inventario.py").read_text(encoding="utf-8")
    assert "list_keys" in texto and "PendingDeletion" in texto and "list_resource_tags" in texto


def test_destruir_evalua_delete_failed_antes_que_cdk_destroy():
    texto = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    assert texto.index('== "DELETE_FAILED"') < texto.index("cdk destroy semana19-base --force")
    assert "elif [[ \"$ESTADO_BASE\" != \"NO_EXISTE\" ]]" in texto


# ---------------------------------------------------------------- encryption and one role per function (plan, activity 3)

# Encryptable resources and the property that ties them to the key. A Lambda counts only if it has environment variables.
CIFRABLES = {
    "AWS::Logs::LogGroup": "KmsKeyId",
    "AWS::SQS::Queue": "KmsMasterKeyId",
    "AWS::SNS::Topic": "KmsMasterKeyId",
    "AWS::S3::Bucket": "BucketEncryption",
    "AWS::ECR::Repository": "EncryptionConfiguration",
    "AWS::RDS::DBInstance": "KmsKeyId",
}


# The project key as the base stack exports it (ARN) and as the base template names it (logical id).
LLAVE_DEL_PROYECTO = ("Llave0AEC6D4F", "semana19-base:ExportsOutputFnGetAttLlave0AEC6D4FArn4D8B99D4")


def _usa_la_llave_del_proyecto(valor) -> bool:
    """True when a property value points at the project key: a reference to the key in the base template, or the
    export that another stack imports. Any other key (AWS managed, another key) fails."""
    texto_valor = json.dumps(valor, sort_keys=True)
    return any(marca in texto_valor for marca in LLAVE_DEL_PROYECTO)


def _usa_la_llave_de_alertas(pila: str, tipo: str, valor) -> bool:
    """Week 20, activity 8 (ADR 0020 §4, option a): the control stack's alerts topic uses the control stack's own
    customer managed key, because control is deployed before base exists. Week 20, activity 9: so does the log group
    of the budget forecast function. Only those two types in control, only that key."""
    return ((pila, tipo) in {(CONTROL, "AWS::SNS::Topic"), (CONTROL, "AWS::Logs::LogGroup")}
            and json.dumps(valor).startswith('{"Fn::GetAtt": ["LlaveAlertas'))


@pytest.mark.parametrize("perfil", PERFILES)
def test_cada_recurso_cifrable_apunta_a_la_llave_del_proyecto(perfil):
    """Stronger than checking that the property exists: the value must point at the project key, so a resource that
    names an AWS managed key or another key fails. Lambda counts only when it has environment variables."""
    vistos = set()
    for n, pl in sintetizar(perfil)["plantillas"].items():
        for tipo, prop in CIFRABLES.items():
            for lid, r in recursos(pl, tipo).items():
                vistos.add(tipo)
                assert prop in r["Properties"], f"{n}/{lid} ({tipo}) sin {prop}"
                valor = r["Properties"][prop]
                assert _usa_la_llave_del_proyecto(valor) or _usa_la_llave_de_alertas(n, tipo, valor), \
                    f"{n}/{lid} ({tipo}) does not use the project key"
        for lid, r in recursos(pl, "AWS::Lambda::Function").items():
            if r["Properties"].get("Environment"):
                vistos.add("AWS::Lambda::Function")
                assert _usa_la_llave_del_proyecto(r["Properties"].get("KmsKeyArn")), f"{n}/{lid} has variables without the key"
    # Not vacuous: the stacks must contain the encryptable types this test is about.
    assert {"AWS::Logs::LogGroup", "AWS::S3::Bucket", "AWS::RDS::DBInstance"} <= vistos


@pytest.mark.parametrize("perfil", PERFILES)
def test_cada_funcion_y_flujo_de_logs_tiene_su_propio_rol(perfil):
    # One role per function: each Lambda and each flow log uses a different role, and no role is shared.
    for n, pl in sintetizar(perfil)["plantillas"].items():
        consumidores = []
        for lid, r in recursos(pl, "AWS::Lambda::Function").items():
            consumidores.append(r["Properties"]["Role"]["Fn::GetAtt"][0])
        for lid, r in recursos(pl, "AWS::EC2::FlowLog").items():
            consumidores.append(r["Properties"]["DeliverLogsPermissionArn"]["Fn::GetAtt"][0])
        assert len(consumidores) == len(set(consumidores)), f"{n}: a role used by more than one function"


@pytest.mark.parametrize("perfil", PERFILES)
def test_solo_el_despliegue_o_un_rol_documentado_crea_roles_y_siempre_con_limite(perfil):
    from excepciones import ROLES_QUE_PUEDEN_CREAR_ROLES as DOCUMENTADOS

    control = sintetizar(perfil)["plantillas"][CONTROL]["Resources"]
    duenos_con_creacion = set()
    for lid, r in control.items():
        if r["Type"] not in ("AWS::IAM::Policy", "AWS::IAM::ManagedPolicy"):
            continue
        for st in r["Properties"]["PolicyDocument"]["Statement"]:
            acciones = st.get("Action", [])
            acciones = [acciones] if isinstance(acciones, str) else acciones
            if st.get("Effect") != "Allow" or "iam:CreateRole" not in acciones:
                continue
            dueno = "Despliegue" if lid.startswith("DespliegueDefaultPolicy") else (
                "EjecucionCfn" if lid.startswith("EjecucionCfn") else lid)
            duenos_con_creacion.add(dueno)
            assert "PermissionsBoundary" in json.dumps(st.get("Condition", {})), f"{lid} creates roles without a permissions boundary"
            assert ARN_LIMITE in texto(st.get("Condition", {})), f"{lid} creates roles with another permissions boundary"
    assert duenos_con_creacion <= {"Despliegue"} | set(DOCUMENTADOS), f"undocumented role creators: {duenos_con_creacion}"
    assert set(DOCUMENTADOS) <= duenos_con_creacion, "a documented exception that no longer creates roles"


# ---------------------------------------------------------------- database (activity 4, first slice)

@pytest.mark.parametrize("perfil", PERFILES)
def test_la_base_de_datos_sigue_su_perfil(perfil):
    """Week 20, activity 9: spike/perfiles.json and ADR 0003 decide a Multi-AZ, deletion-protected, retained database
    for prod; the synth had Single-AZ, unprotected and deleted in both profiles. Lab does not change."""
    cfg = json.loads((S19 / "spike" / "perfiles.json").read_text(encoding="utf-8"))[perfil]
    r = next(iter(recursos(sintetizar(perfil)["plantillas"][DATOS], "AWS::RDS::DBInstance").values()))
    p = r["Properties"]
    assert p["MultiAZ"] is cfg["multi_az_bd"] and p["DeletionProtection"] is cfg["proteccion_borrado_bd"]
    assert r["DeletionPolicy"] == {"DESTROY": "Delete", "RETAIN": "Retain"}[cfg["politica_borrado"]]
    assert ("AvailabilityZone" in p) is (not cfg["multi_az_bd"])   # Multi-AZ picks the AZs itself


@pytest.mark.parametrize("perfil, esperado", [("lab", "Suppressed"), ("prod", "Compliant")])
def test_multi_az_y_proteccion_de_borrado_solo_se_suprimen_en_lab(perfil, esperado):
    """In prod the database meets RDS3 (Multi-AZ) and RDS10 (deletion protection); a suppression there would hide it."""
    filas = {f["Rule ID"]: f["Compliance"] for f in sintetizar(perfil)["nag"][DATOS]
             if f["Resource ID"] == "semana19-datos/PostgreSQL/Resource"}
    assert (filas["AwsSolutions-RDS3"], filas["AwsSolutions-RDS10"]) == (esperado, esperado)
    # cdk-nag reports a resource that meets a rule as Compliant even when it is suppressed, so the template's metadata
    # is checked too: a suppression left in prod would hide a later regression.
    bd = next(iter(recursos(sintetizar(perfil)["plantillas"][DATOS], "AWS::RDS::DBInstance").values()))
    suprimidas = {s["id"] for s in bd.get("Metadata", {}).get("cdk_nag", {}).get("rules_to_suppress", [])}
    reglas = {"AwsSolutions-RDS3", "AwsSolutions-RDS10"}
    assert suprimidas & reglas == (reglas if perfil == "lab" else set())


@pytest.mark.parametrize("perfil", PERFILES)
def test_el_endpoint_de_secretos_esta_en_las_azs_del_perfil(perfil):
    """ADR 0006: interface endpoints in 1 AZ in lab, 3 in prod; the Secrets Manager one was in 1 AZ in both."""
    eps = [r["Properties"] for r in recursos(sintetizar(perfil)["plantillas"][DATOS], "AWS::EC2::VPCEndpoint").values()]
    secretos = [p for p in eps if texto(p["ServiceName"]).endswith(".secretsmanager")]
    assert len(secretos) == 1 and len(secretos[0]["SubnetIds"]) == {"lab": 1, "prod": 3}[perfil]

@pytest.mark.parametrize("perfil", PERFILES)
def test_base_de_datos_cifrada_privada_sin_acceso_publico_con_iam(perfil):
    bd = recursos(sintetizar(perfil)["plantillas"][DATOS], "AWS::RDS::DBInstance")
    assert len(bd) == 1
    p = next(iter(bd.values()))["Properties"]
    assert p["StorageEncrypted"] is True and "KmsKeyId" in p
    assert p["PubliclyAccessible"] is False
    assert p["EnableIAMDatabaseAuthentication"] is True
    assert p["Engine"] == "postgres" and p["DBInstanceClass"] == "db.t4g.micro"
    assert p["AllocatedStorage"] in ("20", 20) and p["StorageType"] == "gp3"
    assert p["BackupRetentionPeriod"] in (1, "1")


@pytest.mark.parametrize("perfil", PERFILES)
def test_postgres_solo_desde_el_cargador(perfil):
    # Ingress is only from the loader security group: 5432 to the database, 443 to the Secrets Manager endpoint.
    pl = sintetizar(perfil)["plantillas"][DATOS]
    ingresos = [r["Properties"] for r in recursos(pl, "AWS::EC2::SecurityGroupIngress").values()]
    assert ingresos, "no ingress rules"
    for r in ingresos:
        assert "CidrIp" not in r and "SourceSecurityGroupId" in r
    bd = [r for r in ingresos if r["FromPort"] == 5432]
    assert len(bd) == 1
    assert "KmsKeyId" not in json.dumps(bd)



def test_desplegar_crea_datos_despues_de_la_base():
    texto = (SCRIPTS / "desplegar.sh").read_text(encoding="utf-8")
    assert texto.index("cdk deploy semana19-base") < texto.index("cdk deploy semana19-datos")


def test_destruir_borra_datos_antes_que_la_red():
    texto = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    assert texto.index("cdk destroy semana19-datos") < texto.index("cdk destroy semana19-base --force")


def test_destruir_vacia_el_bucket_versionado_de_documentos_antes_de_borrar_datos():
    """2026-11-19: semana19-datos ended DELETE_FAILED on DocsKb (versioned, no auto-delete, S3 409)."""
    texto = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    vaciado = texto.index('vaciar_datos.py" --perfil "$PERFIL_ADMIN" --region "$REGION" --si')
    assert texto.index("if existe_stack semana19-datos") < vaciado < texto.index("cdk destroy semana19-datos --force")


def test_vaciar_datos_encuentra_solo_el_bucket_de_documentos_que_queda():
    import importlib.util
    spec = importlib.util.spec_from_file_location("vaciar_datos", SCRIPTS / "vaciar_datos.py")
    V = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(V)

    class Cfn:
        def __init__(self, recursos=None, error=None):
            self.recursos, self.error = recursos, error

        def describe_stack_resources(self, StackName):
            assert StackName == "semana19-datos"
            if self.error:
                raise self.error
            return {"StackResources": self.recursos}

    def r(logico, tipo="AWS::S3::Bucket", estado="DELETE_FAILED", fisico="b-docs"):
        return {"LogicalResourceId": logico, "ResourceType": tipo, "ResourceStatus": estado, "PhysicalResourceId": fisico}

    assert V.bucket_de_documentos(Cfn([r("DocsKb68D14A8C"), r("BaseDeDatos", "AWS::RDS::DBInstance")])) == "b-docs"
    assert V.bucket_de_documentos(Cfn([r("DocsKb68D14A8C", estado="DELETE_COMPLETE")])) is None
    assert V.bucket_de_documentos(Cfn([r("OtroBucket")])) is None
    assert V.bucket_de_documentos(Cfn(error=Exception("Stack with id semana19-datos does not exist"))) is None
    with pytest.raises(RuntimeError):
        V.bucket_de_documentos(Cfn([r("DocsKbA", fisico="a"), r("DocsKbB", fisico="b")]))
    assert V.vaciar.__code__.co_filename == str(SCRIPTS / "vaciar_bootstrap.py")   # reused, not copied


def test_stack_ia_guardrail_por_custom_resource_sin_roles_extra_ni_recurso_de_guardrail():
    import json as _json
    import os as _os
    import subprocess as _sp
    import tempfile as _tf
    out = _tf.mkdtemp(prefix="s19ia_")
    _sp.run([sys.executable, str(APP)], env=dict(_os.environ, CDK_OUTDIR=out), check=True, capture_output=True)
    plantilla = _json.loads((Path(out) / "semana19-ia.template.json").read_text(encoding="utf-8"))
    tipos = [r["Type"] for r in plantilla["Resources"].values()]
    # CloudFormation has no tierConfig: the Guardrail itself is a custom resource, not AWS::Bedrock::Guardrail.
    assert "AWS::Bedrock::Guardrail" not in tipos
    assert tipos.count("AWS::Lambda::Function") == 1 and tipos.count("AWS::Logs::LogGroup") == 1
    # Every role carries the permissions boundary of the project.
    roles = [r for r in plantilla["Resources"].values() if r["Type"] == "AWS::IAM::Role"]
    assert roles and all(r["Properties"].get("PermissionsBoundary") for r in roles)
    custom = [r for r in plantilla["Resources"].values() if r["Type"].startswith("Custom::")
              or r["Type"] == "AWS::CloudFormation::CustomResource"]
    assert len(custom) == 1
    props = custom[0]["Properties"]
    assert "kmsKeyId" in props
    assert props["crossRegionConfig"] == {"guardrailProfileIdentifier": "us.guardrail.v1:0"}
    assert props["contentPolicyConfig"]["tierConfig"] == {"tierName": "STANDARD"}
    assert props["contextualGroundingPolicyConfig"]["tierConfig"] == {"tierName": "CLASSIC"}


def test_perfil_entre_regiones_autorizado_en_la_politica_del_creador_y_en_el_limite():
    # CreateGuardrail with a cross-Region config is authorized against the account-scoped guardrail profile.
    import json as _json
    import os as _os
    import subprocess as _sp
    import tempfile as _tf
    out = _tf.mkdtemp(prefix="s19perfil_")
    _sp.run([sys.executable, str(APP)], env=dict(_os.environ, CDK_OUTDIR=out), check=True, capture_output=True)
    ia = _json.loads((Path(out) / "semana19-ia.template.json").read_text(encoding="utf-8"))
    assert "guardrail-profile/us.guardrail.v1:0" in _json.dumps(ia)
    ctl = _json.loads((Path(out) / "semana19-control.template.json").read_text(encoding="utf-8"))
    assert "guardrail-profile/us.guardrail.v1:0" in _json.dumps(ctl)


# ---------------------------------------------------------------- activity 7: boundary size and AgentCore

def _resuelto(x):
    """A policy document with the intrinsics replaced by values of their real length (12-digit account)."""
    if isinstance(x, dict):
        if "Fn::Join" in x:
            return x["Fn::Join"][0].join(_resuelto(p) for p in x["Fn::Join"][1])
        if "Ref" in x:
            return {"AWS::AccountId": "1" * 12, "AWS::Partition": "aws", "AWS::Region": "us-east-1",
                    "AWS::URLSuffix": "amazonaws.com"}.get(x["Ref"], "x" * 40)
        if "Fn::GetAtt" in x:
            return "x" * 80
        return {k: _resuelto(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_resuelto(v) for v in x]
    return x


@pytest.mark.parametrize("perfil", PERFILES)
def test_politicas_administradas_caben_en_el_limite_de_iam(perfil):
    """IAM counts the managed policy document without whitespace: 6,144 characters at most."""
    for lid, r in recursos(de_control(perfil), "AWS::IAM::ManagedPolicy").items():
        tam = len(json.dumps(_resuelto(r["Properties"]["PolicyDocument"]), separators=(",", ":")))
        assert tam <= 6144, f"{lid}: {tam} caracteres"


def _acciones_del_limite(perfil) -> dict:
    (limite,) = [r for lid, r in recursos(de_control(perfil), "AWS::IAM::ManagedPolicy").items()
                 if r["Properties"].get("ManagedPolicyName") == "semana19-limite"]
    salida = {}
    for st in limite["Properties"]["PolicyDocument"]["Statement"]:
        acciones = st["Action"] if isinstance(st["Action"], list) else [st["Action"]]
        salida[st["Sid"]] = (set(acciones), st)
    return salida


@pytest.mark.parametrize("perfil", PERFILES)
def test_limite_compactado_conserva_las_acciones_sin_arn(perfil):
    """The ten statements merged in activity 7 keep every action they had, on the same resources."""
    lim = _acciones_del_limite(perfil)
    sin_arn, st = lim["SinArnDelLimite"]
    assert st["Resource"] == "*" and "Condition" not in st
    assert sin_arn == {
        "logs:DescribeLogGroups", "logs:DescribeLogStreams", "logs:CreateLogDelivery", "logs:GetLogDelivery",
        "logs:UpdateLogDelivery", "logs:DeleteLogDelivery", "logs:ListLogDeliveries", "logs:PutResourcePolicy",
        "logs:DescribeResourcePolicies", "xray:PutTraceSegments", "xray:PutTelemetryRecords", "xray:GetSamplingRules",
        "xray:GetSamplingTargets", "cloudformation:Describe*", "cloudformation:Get*", "cloudformation:List*",
        "ec2:DescribeSecurityGroups", "ec2:RevokeSecurityGroupIngress", "ec2:RevokeSecurityGroupEgress",
        "ec2:CreateNetworkInterface", "ec2:DescribeNetworkInterfaces", "ec2:DeleteNetworkInterface",
        "ec2:AssignPrivateIpAddresses", "ec2:UnassignPrivateIpAddresses",
        "states:SendTaskSuccess", "states:SendTaskFailure"}
    logs, st = lim["LogsDelLimite"]
    assert logs == {"logs:CreateLogStream", "logs:PutLogEvents"}
    destinos = sorted(texto(r) for r in (st["Resource"] if isinstance(st["Resource"], list) else [st["Resource"]]))
    # Week 20, activity 6 (H10): every function writes to a /semana19/ group of its template, the loader included.
    assert [d.split("log-group:")[1] for d in destinos] == ["/semana19/*"]
    assert "LogsDeLaLambdaDatos" not in lim


@pytest.mark.parametrize("perfil", PERFILES)
def test_limite_deja_al_gateway_evaluar_politicas_y_usar_la_llave(perfil):
    lim = _acciones_del_limite(perfil)
    acciones, st = lim["PolicyDelGatewayDelLimite"]
    assert acciones == {"bedrock-agentcore:AuthorizeAction", "bedrock-agentcore:PartiallyAuthorizeActions",
                        "bedrock-agentcore:GetPolicyEngine"}
    assert sorted(texto(r).rsplit(":", 1)[1] for r in st["Resource"]) == ["gateway/semana19-*", "policy-engine/semana19*"]
    _, kms = lim["KmsParaBedrockDelLimite"]
    servicios = kms["Condition"]["StringEquals"]["kms:ViaService"]
    assert sorted(texto(v).split(".")[0] for v in servicios) == ["bedrock", "bedrock-agentcore"]
    modelo, _ = lim["ModeloDelAgenteDelLimite"]
    assert modelo == {"bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream", "bedrock:GetInferenceProfile",
                      "bedrock:GetFoundationModel"}


def test_bootstrap_pasa_las_cinco_politicas_de_ejecucion():
    script = (SCRIPTS / "desplegar.sh").read_text(encoding="utf-8")
    linea = next(l for l in script.splitlines() if "--cloudformation-execution-policies" in l)
    assert linea.count("$ARN_EJECUCION") == 5 and "$ARN_EJECUCION_AGENTES" in linea
    assert "OutputKey=='ArnEjecucionCfnAgentes'" in script


@pytest.mark.parametrize("perfil", PERFILES)
def test_cloudformation_usa_la_llave_base_via_bedrock_y_agentcore(perfil):
    """Creating the gateway and its policy engine encrypted with the base key needs the caller's grant through
    AgentCore (activity 7); the boundary lets the gateway's role do the same."""
    (ia,) = [r for r in recursos(de_control(perfil), "AWS::IAM::ManagedPolicy").values()
             if any(s.get("Sid") == "LlaveDeLosPromptsPorCfn" for s in r["Properties"]["PolicyDocument"]["Statement"])]
    (st,) = [s for s in ia["Properties"]["PolicyDocument"]["Statement"] if s["Sid"] == "LlaveDeLosPromptsPorCfn"]
    assert sorted(texto(v).split(".")[0] for v in st["Condition"]["StringEquals"]["kms:ViaService"]) == \
        ["bedrock", "bedrock-agentcore"]
    assert {"kms:CreateGrant", "kms:GenerateDataKey*", "kms:Decrypt", "kms:DescribeKey"} <= set(st["Action"])
    acciones, _ = _acciones_del_limite(perfil)["KmsParaBedrockDelLimite"]
    assert {"kms:CreateGrant", "kms:Decrypt", "kms:DescribeKey"} <= acciones and \
        any(a.startswith("kms:GenerateDataKey") for a in acciones)


# ---------------------------------------------------------------- activity 7: teardown of the disposable stacks

def test_destruir_simula_la_actividad7_sin_llamar_a_aws(tmp_path):
    entorno, marcas = _entorno_falso(tmp_path)
    r = subprocess.run(["bash", str(SCRIPTS / "destruir.sh"), "--solo-actividad7"], env=entorno, capture_output=True,
                       text=True)
    assert r.returncode == 0, r.stderr[-800:]
    assert not marcas.exists() and "No AWS calls were made" in r.stdout
    assert r.stdout.index("semana19-agentes-comparacion") < r.stdout.index("semana19-gateway")
    assert "semana19-computo" not in r.stdout and "semana19-base" not in r.stdout


def test_solo_actividad7_y_todo_no_se_combinan(tmp_path):
    entorno, marcas = _entorno_falso(tmp_path)
    r = subprocess.run(["bash", str(SCRIPTS / "destruir.sh"), "--si", "--solo-actividad7", "--todo"], env=entorno,
                       capture_output=True, text=True)
    assert r.returncode == 2 and not marcas.exists()


def test_destruir_actividad7_borra_la_comparacion_luego_el_gateway_y_nada_mas(tmp_path):
    entorno, marcas = _entorno_falso(tmp_path)
    (tmp_path / "bin" / "aws").write_text(f'#!/usr/bin/env bash\necho "aws $*" >> "{marcas}"\necho CREATE_COMPLETE\nexit 0\n',
                                          encoding="utf-8")
    (tmp_path / "bin" / "cdk").write_text(
        f'#!/usr/bin/env bash\necho "cdk COMPUTO=$COMPUTO SIN=$S19_SIN_DEPENDENCIAS $*" >> "{marcas}"\nexit 0\n', encoding="utf-8")
    boto = tmp_path / "bin" / "python-boto"
    boto.write_text(f'#!/usr/bin/env bash\necho "inventario $*" >> "{marcas}"\nexit 0\n', encoding="utf-8")
    boto.chmod(0o755)
    entorno["S19_PYTHON_BOTO"] = str(boto)
    registro = S19 / "resultados" / "tiempos_despliegue.jsonl"
    antes = registro.read_bytes() if registro.exists() else None
    try:
        r = subprocess.run(["bash", str(SCRIPTS / "destruir.sh"), "--si", "--solo-actividad7"], env=entorno,
                           capture_output=True, text=True)
    finally:
        if antes is None:
            registro.unlink(missing_ok=True)
        else:
            registro.write_bytes(antes)
    assert r.returncode == 0, r.stderr[-800:]
    destroy = [l for l in marcas.read_text().splitlines() if l.startswith("cdk")]
    assert [l.split(" destroy ")[1].split()[0] for l in destroy] == ["semana19-agentes-comparacion", "semana19-gateway"]
    assert all("COMPUTO=1 SIN=1" in l and "--exclusively" in l and "--profile semana19-despliegue" in l for l in destroy)
    inventario = [l for l in marcas.read_text().splitlines() if l.startswith("inventario")]
    assert len(inventario) == 1 and "--solo-actividad7" in inventario[0] and "--perfil semana19-lectura" in inventario[0]


def test_destruir_completo_baja_computo_y_la_actividad7_antes_que_datos():
    texto = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    orden = [texto.index(f"destruir_pila_computo {p} ") for p in
             ("semana19-agentes-comparacion", "semana19-gateway", "semana19-computo")]
    assert orden == sorted(orden) and orden[-1] < texto.index("cdk destroy semana19-datos")


def test_destruir_vacia_el_bucket_del_juez_y_borra_sus_trabajos_antes_de_su_stack():
    texto = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    vaciar = texto.index("vaciar_eval.py\" --perfil \"$PERFIL_ADMIN\" --region \"$REGION\" --si")
    assert texto.index("destruir_pila_computo semana19-gateway ") < vaciar < texto.index(
        "destruir_pila_computo semana19-eval ") < texto.index("cdk destroy semana19-datos --force")
    assert texto.index("if [[ \"$SOLO_A7\" == \"1\" ]]") < vaciar   # --solo-actividad7 does not touch it


def test_vaciar_eval_detiene_lo_activo_y_borra_lo_terminado_en_lotes_de_25():
    import importlib.util
    spec = importlib.util.spec_from_file_location("vaciar_eval", SCRIPTS / "vaciar_eval.py")
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)

    class Bedrock:
        def __init__(self):
            self.detenidos, self.lotes = [], []

        def stop_evaluation_job(self, jobIdentifier):
            self.detenidos.append(jobIdentifier)

        def batch_delete_evaluation_job(self, jobIdentifiers):
            self.lotes.append(len(jobIdentifiers))
            return {"evaluationJobs": [{"jobIdentifier": j} for j in jobIdentifiers], "errors": []}

    lista = [{"arn": f"a{i}", "nombre": f"semana19-juez-{i}", "estado": "Completed"} for i in range(30)]
    lista.append({"arn": "corre", "nombre": "semana19-juez-x", "estado": "InProgress"})
    b = Bedrock()
    assert v.borrar_trabajos(b, lista, si=False)["borrados"] == 0 and b.lotes == []
    r = v.borrar_trabajos(b, lista, si=True)
    assert b.lotes == [25, 5] and b.detenidos == ["corre"] and r["borrados"] == 30 and r["detenidos"] == 1
    assert r["por_estado"] == {"Completed": 30, "InProgress": 1}


def test_el_inventario_cuenta_los_trabajos_del_juez():
    inv = _inventario_modulo()
    assert "trabajos_evaluacion_bedrock" in inv.categorias(None, "us-east-1")
    assert "trabajos_evaluacion_bedrock" not in inv.permitidos(True)   # nothing of the judge may be left


def _inventario_modulo():
    import importlib.util
    spec = importlib.util.spec_from_file_location("inv7", SCRIPTS / "inventario.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _SesionInventario:
    """Only the AgentCore control plane and Bedrock Agents answer; any other client fails the test."""

    def __init__(self, motores=(), agentes=(), gateways=()):
        self.datos = {"motores": motores, "agentes": agentes, "gateways": gateways}

    def client(self, servicio, region_name=None):
        datos = self.datos

        class Paginador:
            def __init__(self, clave, nombres, campo):
                self.r = [{clave: [{campo: n} for n in nombres]}]

            def paginate(self):
                return self.r

        class AgentCore:
            def list_policy_engines(self, **kw):
                return {"policyEngines": [{"name": n} for n in datos["motores"]]}

            def get_paginator(self, op):
                assert op == "list_gateways"
                return Paginador("items", datos["gateways"], "name")

        class Agentes:
            def get_paginator(self, op):
                assert op == "list_agents"
                return Paginador("agentSummaries", datos["agentes"], "agentName")

        if servicio == "bedrock-agentcore-control":
            return AgentCore()
        if servicio == "bedrock-agent":
            return Agentes()
        raise AssertionError(f"--solo-actividad7 does not query {servicio}")


def test_inventario_de_la_actividad7_solo_mira_sus_categorias():
    inv = _inventario_modulo()
    assert set(inv.CATEGORIAS_ACTIVIDAD7) == {"gateways_agentcore", "motores_de_politicas_agentcore", "agentes_bedrock"}
    limpio = inv.inventario(_SesionInventario(motores=["otro_motor"]), "us-east-1", solo=inv.CATEGORIAS_ACTIVIDAD7)
    assert limpio["quedan"] == "nada" and limpio["total"] == 0 and limpio["no_medido"] == []
    sucio = inv.inventario(_SesionInventario(motores=["semana19_politicas"], agentes=["semana19-agentes-comparacion"]),
                           "us-east-1", solo=inv.CATEGORIAS_ACTIVIDAD7)
    assert sucio["quedan"] == "revisar"
    assert sucio["inesperados"] == {"motores_de_politicas_agentcore": ["semana19_politicas"],
                                    "agentes_bedrock": ["semana19-agentes-comparacion"]}


class _SesionAlertas:
    """Week 20, activity 8: only SNS and CloudWatch answer; any other client fails the test. Each list also holds a
    name outside the project, which the inventory must not report."""

    def __init__(self, temas=(), alarmas=(), tableros=()):
        self.datos = {"temas": [*temas, "otro-tema"], "alarmas": [*alarmas, "otra-alarma"],
                      "tableros": [*tableros, "otro-tablero"]}

    def client(self, servicio, region_name=None):
        datos = self.datos

        class Paginador:
            def __init__(self, paginas):
                self.paginas = paginas

            def paginate(self, **kw):
                return self.paginas

        class Sns:
            def get_paginator(self, op):
                assert op == "list_topics"
                return Paginador([{"Topics": [{"TopicArn": f"arn:aws:sns:us-east-1:cuenta:{n}"} for n in datos["temas"]]}])

        class CloudWatch:
            def get_paginator(self, op):
                if op == "describe_alarms":
                    return Paginador([{"MetricAlarms": [{"AlarmName": n} for n in datos["alarmas"]],
                                       "CompositeAlarms": []}])
                assert op == "list_dashboards"
                return Paginador([{"DashboardEntries": [{"DashboardName": n} for n in datos["tableros"]]}])

        if servicio == "sns":
            return Sns()
        if servicio == "cloudwatch":
            return CloudWatch()
        raise AssertionError(f"the activity 8 categories do not query {servicio}")


def test_inventario_ve_el_tema_las_alarmas_y_el_tablero_de_la_actividad8():
    inv = _inventario_modulo()
    assert set(inv.CATEGORIAS_ACTIVIDAD8) == {"temas_sns", "alarmas_cloudwatch", "tableros_cloudwatch"}
    propios = dict(temas=[T.TEMA], alarmas=list(T.ALARMAS), tableros=[T.TABLERO])
    con_control = inv.inventario(_SesionAlertas(**propios), "us-east-1", con_control=True, solo=inv.CATEGORIAS_ACTIVIDAD8)
    assert con_control["quedan"] == "nada" and con_control["no_medido"] == []
    assert con_control["esperados"]["alarmas_cloudwatch"] == list(T.ALARMAS)
    # After destruir.sh --todo nothing of the control stack may be left: the same names are now leftovers.
    sin_control = inv.inventario(_SesionAlertas(**propios), "us-east-1", solo=inv.CATEGORIAS_ACTIVIDAD8)
    assert sin_control["quedan"] == "revisar"
    assert sin_control["inesperados"] == {"temas_sns": [T.TEMA], "alarmas_cloudwatch": list(T.ALARMAS),
                                          "tableros_cloudwatch": [T.TABLERO]}
    # With the control kept, an alarm that is not one of the four is still a leftover.
    extra = inv.inventario(_SesionAlertas(temas=[T.TEMA], alarmas=[*T.ALARMAS, "semana19-vieja"], tableros=[T.TABLERO]),
                           "us-east-1", con_control=True, solo=inv.CATEGORIAS_ACTIVIDAD8)
    assert extra["inesperados"] == {"alarmas_cloudwatch": ["semana19-vieja"]}


def test_con_control_se_permite_la_llave_de_alertas_y_nada_mas_por_alias():
    assert _inventario_modulo().permitidos(True)["llaves_kms_por_alias"] == {T.ALIAS_LLAVE}
    assert "llaves_kms_por_alias" not in _inventario_modulo().permitidos(False)


def test_con_control_se_permite_la_quinta_politica_de_ejecucion():
    assert "semana19-cfn-exec-agentes" in _inventario_modulo().permitidos(True)["politicas_iam_locales"]
@pytest.mark.parametrize("perfil", PERFILES)
def test_cloudformation_administra_las_politicas_de_los_roles_de_la_actividad7(perfil):
    """CreateRole carries the boundary key; GetRolePolicy and PutRolePolicy do not (the first deploy of the comparison
    stack failed on iam:GetRolePolicy, 2026-11-18), so they are allowed on the two stacks' role names only."""
    (pol,) = [r for r in recursos(de_control(perfil), "AWS::IAM::ManagedPolicy").values()
              if any(s.get("Sid") == "RolesDeActividad7PorCfn" for s in r["Properties"]["PolicyDocument"]["Statement"])]
    (st,) = [s for s in pol["Properties"]["PolicyDocument"]["Statement"] if s["Sid"] == "RolesDeActividad7PorCfn"]
    assert {"iam:GetRolePolicy", "iam:PutRolePolicy", "iam:DeleteRolePolicy", "iam:DeleteRole"} <= set(st["Action"])
    assert "iam:CreateRole" not in st["Action"] and "iam:PutRolePermissionsBoundary" not in st["Action"]
    assert "iam:DeleteRolePermissionsBoundary" not in st["Action"] and "Condition" not in st
    assert sorted(texto(r).split(":role/")[1] for r in st["Resource"]) == ["semana19-agentes-comparacion-*",
                                                                         "semana19-gateway-*"]


@pytest.mark.parametrize("perfil", PERFILES)
def test_limite_deja_usar_llaves_sin_via_service_solo_a_tres_roles(perfil):
    """KMS called by the role itself, with no kms:ViaService: AgentCore encrypts the target's configuration as the
    gateway's role (first deploy 2026-11-18); Step Functions encrypts executions as the state machine's role, and
    kms:ViaService on that role can stop executions (step-functions/latest/dg/encryption-at-rest.html); the Knowledge
    Base's role encrypts the ingestion's transient data (bedrock/latest/userguide/encryption-kb.html). Week 20,
    activity 6 (H10): these three roles only."""
    acciones, st = _acciones_del_limite(perfil)["KmsDirectoDelLimite"]
    assert acciones == {"kms:Decrypt", "kms:GenerateDataKey", "kms:DescribeKey", "kms:CreateGrant"}
    roles = sorted(texto(r).rsplit(":role/", 1)[1] for r in st["Condition"]["ArnLike"]["aws:PrincipalArn"])
    assert roles == ["semana19-aprobacion-sfn", "semana19-gateway-*", "semana19-kb"]
    assert list(st["Condition"]) == ["ArnLike"]


@pytest.mark.parametrize("perfil", PERFILES)
def test_ejecucion_crea_la_identidad_del_gateway_en_el_directorio_default(perfil):
    """The first gateway failed on CreateWorkloadIdentity over workload-identity-directory/default (2026-11-18): the
    directory itself and the gateway's identities only, not other workload identities."""
    (pol,) = [r for r in recursos(de_control(perfil), "AWS::IAM::ManagedPolicy").values()
              if any(s.get("Sid") == "IdentidadDelGatewayPorCfn" for s in r["Properties"]["PolicyDocument"]["Statement"])]
    (st,) = [s for s in pol["Properties"]["PolicyDocument"]["Statement"] if s["Sid"] == "IdentidadDelGatewayPorCfn"]
    assert set(st["Action"]) == {"bedrock-agentcore:CreateWorkloadIdentity", "bedrock-agentcore:GetWorkloadIdentity",
                                 "bedrock-agentcore:UpdateWorkloadIdentity", "bedrock-agentcore:DeleteWorkloadIdentity"}
    assert sorted(texto(r).rsplit("}:", 1)[-1] for r in st["Resource"]) == [
        "workload-identity-directory/default", "workload-identity-directory/default/workload-identity/semana19-gateway-*"]


# ---------------------------------------------------------------- activity 8: the judge's stack semana19-eval

@lru_cache(maxsize=None)
def de_eval(perfil):
    return _plantilla_computo(perfil, "semana19-eval")


def _acciones(st) -> set:
    return set(st["Action"] if isinstance(st["Action"], list) else [st["Action"]])


@pytest.mark.parametrize("perfil", PERFILES)
def test_el_bucket_del_juez_esta_cifrado_cerrado_y_caduca(perfil):
    (b,) = recursos(de_eval(perfil), "AWS::S3::Bucket").values()
    p = b["Properties"]
    (cifrado,) = p["BucketEncryption"]["ServerSideEncryptionConfiguration"]
    assert cifrado["ServerSideEncryptionByDefault"]["SSEAlgorithm"] == "aws:kms" and cifrado["BucketKeyEnabled"] is True
    assert "semana19-base" in texto(cifrado["ServerSideEncryptionByDefault"]["KMSMasterKeyID"])   # the base key, imported
    assert all(p["PublicAccessBlockConfiguration"][k] for k in ("BlockPublicAcls", "BlockPublicPolicy", "IgnorePublicAcls",
                                                                 "RestrictPublicBuckets"))
    assert "VersioningConfiguration" not in p and b["DeletionPolicy"] == "Delete"
    (regla,) = [r for r in p["LifecycleConfiguration"]["Rules"] if r["Id"] == "caducan"]   # week 20 adds caduca-lote
    assert regla["ExpirationInDays"] == 7 and regla["Status"] == "Enabled" and "Prefix" not in regla
    (politica,) = recursos(de_eval(perfil), "AWS::S3::BucketPolicy").values()
    (tls,) = politica["Properties"]["PolicyDocument"]["Statement"]
    assert tls["Effect"] == "Deny" and tls["Condition"] == {"Bool": {"aws:SecureTransport": "false"}}


@pytest.mark.parametrize("perfil", PERFILES)
def test_el_rol_del_juez_lo_asume_bedrock_de_esta_cuenta_solo_para_evaluaciones(perfil):
    (rol,) = [r for k, r in recursos(de_eval(perfil), "AWS::IAM::Role").items() if k.startswith("RolJuez")]
    (confianza,) = rol["Properties"]["AssumeRolePolicyDocument"]["Statement"]
    assert confianza["Principal"] == {"Service": "bedrock.amazonaws.com"} and confianza["Action"] == "sts:AssumeRole"
    assert "AWS::AccountId" in texto(confianza["Condition"]["StringEquals"]["aws:SourceAccount"])
    assert texto(confianza["Condition"]["ArnLike"]["aws:SourceArn"]).endswith(":evaluation-job/*")
    assert "semana19-limite" in texto(rol["Properties"]["PermissionsBoundary"])


@pytest.mark.parametrize("perfil", PERFILES)
def test_el_rol_del_juez_solo_puede_el_modelo_juez_su_bucket_y_la_llave_por_s3(perfil):
    sts = {st["Sid"]: st for lid, tipo, st in declaraciones(de_eval(perfil))
           if tipo == "AWS::IAM::Policy" and lid.startswith("RolJuez")}      # week 20 adds the batch job's RolLote
    assert set(sts) == {"ModeloDelJuez", "BucketDelJuez", "LlaveDelBucketViaS3"}
    assert _acciones(sts["ModeloDelJuez"]) == {"bedrock:InvokeModel", "bedrock:CreateModelInvocationJob",
                                               "bedrock:StopModelInvocationJob"}
    destinos = [texto(r) for r in sts["ModeloDelJuez"]["Resource"]]
    assert sum(d.endswith("inference-profile/us.amazon.nova-pro-v1:0") for d in destinos) == 1
    assert sorted(re.search(r"bedrock:([a-z0-9-]+)::foundation-model/amazon.nova-pro-v1:0$", d).group(1)
                  for d in destinos if "foundation-model" in d) == ["us-east-1", "us-east-2", "us-west-2"]
    assert all("anthropic" not in d for d in destinos)        # the judge is not the evaluated model
    assert all("Juez" in texto(r) and "*" not in texto(r).replace("/*", "") for r in sts["BucketDelJuez"]["Resource"])
    assert sts["LlaveDelBucketViaS3"]["Condition"]["StringEquals"]["kms:ViaService"].startswith("s3.")


@pytest.mark.parametrize("perfil", PERFILES)
def test_lo_que_pide_el_rol_del_juez_cabe_en_el_limite(perfil):
    """A role's grant outside the boundary is denied at run time: each action of the judge's role is in the boundary."""
    lim = _acciones_del_limite(perfil)
    del_limite = set().union(*(a for a, _ in lim.values()))
    rol = set().union(*(_acciones(st) for _, tipo, st in declaraciones(de_eval(perfil)) if tipo == "AWS::IAM::Policy"))
    assert rol <= del_limite, sorted(rol - del_limite)
    _, bucket = lim["BucketDelJuezDelLimite"]
    assert [texto(bucket["Resource"]).rsplit(":", 1)[1]] == ["semana19-eval-*"]   # also its objects: * spans "/"
    _, modelo = lim["ModeloDelJuezDelLimite"]
    assert any(texto(r).endswith("inference-profile/us.amazon.nova-pro-v1:0") for r in modelo["Resource"])


@pytest.mark.parametrize("perfil", PERFILES)
def test_las_fusiones_del_limite_conservan_permisos(perfil):
    lim = _acciones_del_limite(perfil)
    assert "KmsParaDynamoDelLimite" not in lim and "CifrarSoloViaS3YSecretos" not in lim and "DocsDatosLeer" not in lim
    acciones, kms = lim["KmsViaServiciosDelLimite"]
    assert acciones == {"kms:Decrypt", "kms:Encrypt", "kms:GenerateDataKey*", "kms:DescribeKey"}
    assert sorted(texto(v).split(".")[0] for v in kms["Condition"]["StringEquals"]["kms:ViaService"]) == [
        "dynamodb", "s3", "secretsmanager"]
    acciones, docs = lim["DocsDatosLeerYListar"]
    assert acciones == {"s3:GetObject", "s3:ListBucket"}
    assert [texto(docs["Resource"]).rsplit(":", 1)[1]] == ["semana19-datos*"]   # also its objects: * spans "/"


@pytest.mark.parametrize("perfil", PERFILES)
def test_la_politica_de_ejecucion_cubre_el_stack_del_juez(perfil):
    (ia,) = [r for r in recursos(de_control(perfil), "AWS::IAM::ManagedPolicy").values()
             if r["Properties"].get("ManagedPolicyName") == "semana19-cfn-exec-ia"]
    sts = {s["Sid"]: s for s in ia["Properties"]["PolicyDocument"]["Statement"]}
    assert {"s3:CreateBucket", "s3:DeleteBucket", "s3:PutLifecycleConfiguration", "s3:PutEncryptionConfiguration",
            "s3:PutBucketPolicy"} <= _acciones(sts["BucketDelJuezPorCfn"])
    assert texto(sts["BucketDelJuezPorCfn"]["Resource"]).endswith(":s3:::semana19-eval-*")
    assert {"iam:PutRolePolicy", "iam:DeleteRole"} <= _acciones(sts["RolDelJuezPorCfn"])


@pytest.mark.parametrize("perfil", PERFILES)
def test_el_stack_del_juez_da_lo_que_lee_juez_bedrock(perfil):
    assert set(de_eval(perfil)["Outputs"]) == {"BucketJuez", "ArnRolJuez", "ArnLlave", "ArnRolLote"}
    fuente = (S19 / "eval" / "juez_bedrock.py").read_text(encoding="utf-8")
    assert all(f'"{k}"' in fuente for k in ("BucketJuez", "ArnRolJuez", "ArnLlave"))


def test_destruir_reintenta_control_solo_si_fallo_el_limite_de_permisos():
    """2026-11-19: semana19-control ended DELETE_FAILED on semana19-limite only (409, its roles still deleting)."""
    texto = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    paso4 = texto[texto.index("== Step 4: delete semana19-control"):texto.index("== Step 4c")]
    assert 'if [[ "$fallidos" != Limite* || "$fallidos" == *[[:space:]]* ]]; then' in paso4
    assert paso4.index("exit 1") < paso4.index("Step 4b")   # anything other than the boundary alone stops
    assert paso4.count("aws cloudformation delete-stack --stack-name semana19-control") == 2


def test_destruir_borra_los_log_groups_implicitos_de_lambda_despues_de_las_pilas_y_antes_del_inventario():
    """2026-11-19: the datos loader left /aws/lambda/semana19-datos-Cargador... outside CloudFormation."""
    texto = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    borrar = texto.index('aws logs delete-log-group --log-group-name "$grupo"')
    assert texto.index("== Step 4: delete semana19-control") < borrar < texto.index('echo "== Step 5: inventory')
    assert "--log-group-name-prefix /aws/lambda/semana19- " in texto   # the project's functions only



@pytest.mark.parametrize("perfil", PERFILES)
def test_la_ejecucion_del_base_etiqueta_sus_roles_sin_la_llave_del_limite(perfil):
    """CloudFormation tags a new role with its own TagRole call, which carries no iam:PermissionsBoundary, so the
    boundary condition of RolesConLimite cannot cover it (2026-11-21, semana19-flow-logs)."""
    declaraciones = [d for r in recursos(de_control(perfil), "AWS::IAM::ManagedPolicy").values()
                     for d in r["Properties"]["PolicyDocument"]["Statement"]]
    (etiquetar,) = [d for d in declaraciones if d.get("Sid") == "EtiquetarRolesDelBase"]
    assert sorted(etiquetar["Action"]) == ["iam:TagRole", "iam:UntagRole"] and "Condition" not in etiquetar
    recursos_ = json.dumps(etiquetar["Resource"])
    assert "role/semana19-flow-logs" in recursos_ and "role/semana19-base-*" in recursos_


@pytest.mark.parametrize("perfil", PERFILES)
def test_la_ejecucion_del_computo_etiqueta_el_stage_del_api(perfil):
    """The AWS::ApiGatewayV2::Stage handler checks apigateway:TagResource. ValidatePolicy calls it INVALID_ACTION;
    without it semana19-computo failed with AccessDenied (2026-11-21)."""
    declaraciones = [d for r in recursos(de_control(perfil), "AWS::IAM::ManagedPolicy").values()
                     for d in r["Properties"]["PolicyDocument"]["Statement"]]
    (api,) = [d for d in declaraciones if d.get("Sid") == "ApiHttpPorCfn"]
    assert {"apigateway:TagResource", "apigateway:UntagResource"} <= set(api["Action"])


@pytest.mark.parametrize("perfil", PERFILES)
def test_la_ejecucion_del_computo_configura_la_invocacion_asincrona_del_agente(perfil):
    """retry_attempts=0 synthesizes an AWS::Lambda::EventInvokeConfig; its handler needs the four calls, or the stack
    and its rollback fail (2026-11-21)."""
    declaraciones = [d for r in recursos(de_control(perfil), "AWS::IAM::ManagedPolicy").values()
                     for d in r["Properties"]["PolicyDocument"]["Statement"]]
    (config,) = [d for d in declaraciones if d.get("Sid") == "ConfigAsincronaDelAgente"]
    assert sorted(config["Action"]) == sorted(f"lambda:{v}FunctionEventInvokeConfig" for v in ("Put", "Get", "Update",
                                                                                               "Delete"))
    assert "function:semana19-computo-FuncionAgente*" in json.dumps(config["Resource"])


def test_desplegar_sintetiza_y_despliega_con_computo_para_que_existan_sus_exports():
    """2026-11-21: base, datos and ia deployed without COMPUTO=1 lacked the exports semana19-computo imports."""
    texto = (SCRIPTS / "desplegar.sh").read_text(encoding="utf-8")
    assert texto.index("\nexport COMPUTO=1\n") < texto.index("\nsintetizar() {")
    assert "COMPUTO=0" not in texto and "unset COMPUTO" not in texto


@pytest.mark.parametrize("perfil, esperado", [("lab", (3, 3, 1)), ("prod", (9, 3, 1))])
def test_el_perfil_de_v4_cuenta_lo_que_sintetiza_el_stack(perfil, esperado):
    """Week 20, activity 9 (ADR 0021): v4's lab per-hour counts are the synthesized stack's, so a stack change breaks
    this test before it breaks the quotation. The CDK bootstrap's key is not in the templates: desplegar.sh creates it
    with --bootstrap-customer-key (week 20, activity 6, H14)."""
    spec = importlib.util.spec_from_file_location("modelo_v4_cdk", S19 / "costos" / "modelo.py")
    M = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = M   # dataclass looks its module up there
    spec.loader.exec_module(M)
    recursos = [r for p in sintetizar(perfil)["plantillas"].values() for r in p["Resources"].values()]
    interfaz = [r for r in recursos if r["Type"] == "AWS::EC2::VPCEndpoint"
                and r["Properties"].get("VpcEndpointType") == "Interface"]
    endpoint_az = sum(len(r["Properties"]["SubnetIds"]) for r in interfaz)
    llaves = sum(r["Type"] == "AWS::KMS::Key" for r in recursos)
    secretos = sum(r["Type"] == "AWS::SecretsManager::Secret" for r in recursos)
    assert "--bootstrap-customer-key" in (SCRIPTS / "desplegar.sh").read_text(encoding="utf-8")
    v4 = M.PERFILES_V4[perfil]
    assert (v4["endpoint_az"], v4["llaves_kms"], v4["secretos"]) == (endpoint_az, llaves + 1, secretos) == esperado
    rds = [r["Properties"] for r in recursos if r["Type"] == "AWS::RDS::DBInstance"]
    assert [p["MultiAZ"] for p in rds] == [v4["rds_multi_az"]]


@pytest.mark.parametrize("perfil", PERFILES)
def test_la_funcion_del_pronostico_solo_lee_su_presupuesto(perfil):
    """Week 20, activity 9 (option c): ARM (its price is the M one of precios.json), 128 MB, 10 s, one concurrent
    execution, and a role that can only read the budget semana19 and write to its own log group."""
    pl = sintetizar(perfil)["plantillas"][CONTROL]
    (f,) = [r["Properties"] for k, r in recursos(pl, "AWS::Lambda::Function").items() if k.startswith("FuncionPronostico")]
    assert (f["Architectures"], f["MemorySize"], f["Timeout"], f["ReservedConcurrentExecutions"]) == (["arm64"], 128, 10, 1)
    assert "Environment" not in f
    (rol,) = [r["Properties"] for k, r in recursos(pl, "AWS::IAM::Role").items() if k.startswith("RolPronostico")]
    assert "ManagedPolicyArns" not in rol
    (politica,) = rol["Policies"]
    acciones = {s["Sid"]: s["Action"] for s in politica["PolicyDocument"]["Statement"]}
    assert acciones == {"LeerElPresupuesto": "budgets:ViewBudget",
                        "EscribirSusLogs": ["logs:CreateLogStream", "logs:PutLogEvents"]}
    (leer,) = [s for s in politica["PolicyDocument"]["Statement"] if s["Sid"] == "LeerElPresupuesto"]
    assert json.dumps(leer["Resource"]).endswith(':budget/semana19"]]}')
