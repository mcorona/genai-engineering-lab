"""Week 19, activity 9, step 2: the read-only checks of the deployed stack, offline (Stubber and simulated state; no AWS).

Each check must pass on a good state and catch its simulated bad case: a bucket without the key, a security group open
to 0.0.0.0/0, a route to an internet gateway, an open endpoint policy, a Principal "*" without a condition.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

import boto3
import pytest
from botocore.exceptions import ClientError
from botocore.stub import Stubber

S19 = Path(__file__).absolute().parents[1]
spec = importlib.util.spec_from_file_location("verificar_desplegado", S19 / "seguridad" / "verificar_desplegado.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)

CUENTA = "123456789012"
LLAVE_ID = "1234abcd-12ab-34cd-56ef-1234567890ab"
LLAVE = f"arn:aws:kms:us-east-1:{CUENTA}:key/{LLAVE_ID}"
DESDE = datetime(2026, 11, 22, tzinfo=timezone.utc)


def _cliente(servicio):
    return boto3.client(servicio, region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="x")


def _stub(servicio):
    c = _cliente(servicio)
    s = Stubber(c)
    s.activate()
    return c, s


def _cuenta_abierta(principal="*", condicion=None):
    s = {"Effect": "Allow", "Principal": principal, "Action": "*", "Resource": "*"}
    if condicion:
        s["Condition"] = condicion
    return json.dumps({"Version": "2012-10-17", "Statement": [s]})


LIMITADA = _cuenta_abierta(condicion={"StringEquals": {"aws:PrincipalAccount": CUENTA}})
DESTINO_APROBACION = f"arn:aws:logs:us-east-1:{CUENTA}:log-group:/semana19/computo/aprobacion:*"
POLITICA_DE_LLAVE = {"Version": "2012-10-17", "Statement": [
    {"Sid": "RaizDeLaCuenta", "Effect": "Allow", "Principal": {"AWS": f"arn:aws:iam::{CUENTA}:root"},
     "Action": "kms:*", "Resource": "*"},
    {"Sid": "DeliveryDeLogsDescifra", "Effect": "Allow", "Principal": {"Service": "delivery.logs.amazonaws.com"},
     "Action": "kms:Decrypt", "Resource": "*",
     "Condition": {"StringEquals": {"aws:SourceAccount": CUENTA},
                   "ArnLike": {"aws:SourceArn": f"arn:aws:logs:us-east-1:{CUENTA}:*"}}},
    {"Sid": "LogsDelProyectoConLaLlave", "Effect": "Allow",
     "Principal": {"Service": "logs.us-east-1.amazonaws.com"}, "Action": "kms:Decrypt", "Resource": "*",
     "Condition": {"ArnLike": {"kms:EncryptionContext:aws:logs:arn":
                               f"arn:aws:logs:us-east-1:{CUENTA}:log-group:semana19-*"}}},
]}


def _declaracion_de_entrega(**cambios):
    s = copy.deepcopy(POLITICA_DE_LLAVE["Statement"][1])
    s.update(cambios)
    return s


def _politica_con_entrega(*extras):
    p = copy.deepcopy(POLITICA_DE_LLAVE)
    p["Statement"] = [s for s in p["Statement"] if s.get("Sid") != "DeliveryDeLogsDescifra"] + [
        copy.deepcopy(x) for x in extras]
    return json.dumps(p)


def _politica_de_endpoint(*, principal=CUENTA, recurso=None):
    condicion = {"StringEquals": {"aws:PrincipalAccount": principal}}
    if recurso is not None:
        condicion["StringEquals"]["aws:ResourceAccount"] = recurso
    return _cuenta_abierta(condicion=condicion)


def estado_bueno() -> dict:
    return {
        "cuenta": CUENTA, "llave": {"arn": LLAVE, "id": LLAVE_ID}, "recursos": {"AWS::S3::Bucket": 1},
        "cifrado": [
            {"tipo": "AWS::S3::Bucket", "id": "semana19-datos-docs", "llave": LLAVE},
            {"tipo": "AWS::Logs::LogGroup", "id": "/semana19/agente", "llave": LLAVE},
            {"tipo": "AWS::RDS::DBInstance", "id": "semana19-bd", "llave": LLAVE},
            {"tipo": "AWS::DynamoDB::Table", "id": "semana19-tokens", "llave": LLAVE},
            {"tipo": "Guardrail", "id": "gr1", "llave": LLAVE},
            {"tipo": "AWS::SecretsManager::Secret", "id": "s", "llave": "alias/semana19"},
        ],
        "buckets": [{"id": "semana19-datos-docs", "leido": True, "es_publico": False, "politica": json.dumps({
            "Statement": [{"Effect": "Deny", "Principal": {"AWS": "*"}, "Action": "s3:*", "Resource": "*",
                           "Condition": {"Bool": {"aws:SecureTransport": "false"}}}]}),
            "bloqueo_publico": {"BlockPublicAcls": True, "IgnorePublicAcls": True, "BlockPublicPolicy": True,
                                "RestrictPublicBuckets": True}}],
        "rds": [{"id": "semana19-bd", "publica": False, "vpc": "vpc-1", "subredes": ["subnet-a"]}],
        "lambdas": [{"nombre": "semana19-herramientas", "url": False, "vpc": "vpc-1", "subredes": ["subnet-a"],
                     "politica": json.dumps({"Statement": [{"Effect": "Allow",
                                                            "Principal": {"Service": "apigateway.amazonaws.com"},
                                                            "Action": "lambda:InvokeFunction", "Resource": "*",
                                                            "Condition": {"ArnLike": {"AWS:SourceArn": "arn:x"}}}]})},
                    {"nombre": "semana19-agente", "url": False, "vpc": None, "subredes": [], "politica": None}],
        "politicas": [{"recurso": "alias/semana19", "politica": json.dumps(POLITICA_DE_LLAVE)}],
        "rutas_api": [{"api": "a1", "ruta": "POST /consultas", "autorizacion": "JWT"}],
        "gateways": [{"id": "gw1", "autorizador": "CUSTOM_JWT"}],
        "vpcs": ["vpc-1"],
        "subredes": {"subnet-a": {"tabla": "rtb-1", "rutas": [{"destino": "10.0.0.0/16", "objetivo": "local"},
                                                              {"destino": "pl-63a5400a", "objetivo": "vpce-s3"}]}},
        "igw": [], "nat": [], "interfaces_rds": [{"id": "eni-1", "ip_publica": None}],
        "grupos": [{"id": "sg-1", "nombre": "semana19-rds", "entrada": []}],
        "endpoints": [{"id": "vpce-1", "servicio": "com.amazonaws.us-east-1.logs", "tipo": "Interface",
                       "politica": LIMITADA}],
        "cloudtrail": [{"evento": "Converse", "rol": "semana19-computo-FuncionAgenteServiceRole-X", "error": None,
                        "hora": "t"}],
        "roles_esperados": {"semana19-computo-FuncionAgenteServiceRole-X": "the agent"},
        "maquinas": [{"nombre": "semana19-aprobacion",
                      "logging": {"level": "ALL", "includeExecutionData": False, "destinations": [
                          {"cloudWatchLogsLogGroup": {"logGroupArn": DESTINO_APROBACION}}]},
                      "trazado": {"enabled": False}}],
        "guardrail": {"id": "gr1", "pii": [{"type": "EMAIL", "action": "ANONYMIZE"},
                                           {"type": "US_SOCIAL_SECURITY_NUMBER", "action": "BLOCK"}]},
        "entrega_logs": None,
    }


def test_el_estado_bueno_pasa_los_siete_checks():
    e = estado_bueno()
    assert {n: f(e)["veredicto"] for n, f in V.CHECKS.items()} == {n: "ok" for n in V.CHECKS}


# ---------- each check catches its bad case ----------

def _bucket_sin_la_llave(e):
    e["cifrado"][0]["llave"] = "SSE-S3"


def _otra_llave_cmk(e):
    e["cifrado"][2]["llave"] = f"arn:aws:kms:us-east-1:{CUENTA}:key/ffffffff-0000-0000-0000-000000000000"


def _bucket_con_principal_estrella(e):
    e["buckets"][0]["politica"] = _cuenta_abierta({"AWS": "*"})


def _bucket_sin_bloqueo(e):
    e["buckets"][0]["bloqueo_publico"]["RestrictPublicBuckets"] = False


def _lambda_con_url(e):
    e["lambdas"][1]["url"] = True


def _lambda_con_principal_estrella(e):
    e["lambdas"][1]["politica"] = _cuenta_abierta()


def _llave_con_principal_estrella(e):
    e["politicas"][0]["politica"] = _cuenta_abierta()


def _ruta_sin_autorizador(e):
    e["rutas_api"].append({"api": "a1", "ruta": "GET /abierta", "autorizacion": "NONE"})


def _gateway_sin_autorizador(e):
    e["gateways"][0]["autorizador"] = None


def _rds_publica(e):
    e["rds"][0]["publica"] = True


def _rds_con_ip_publica(e):
    e["interfaces_rds"][0]["ip_publica"] = "203.0.113.10"


def _ruta_a_igw(e):
    e["subredes"]["subnet-a"]["rutas"].append({"destino": "0.0.0.0/0", "objetivo": "igw-1"})


def _ruta_ipv6_abierta(e):
    e["subredes"]["subnet-a"]["rutas"].append({"destino": "::/0", "objetivo": "eigw-1"})


def _igw_en_la_vpc(e):
    e["igw"] = ["igw-1"]


def _nat_en_la_vpc(e):
    e["nat"] = ["nat-1"]


def _sg_abierto(e):
    e["grupos"][0]["entrada"] = ["0.0.0.0/0"]


def _endpoint_abierto(e):
    e["endpoints"][0]["politica"] = _cuenta_abierta()


def _endpoint_sin_politica(e):
    e["endpoints"][0]["politica"] = None


def _endpoint_de_otra_cuenta(e):
    e["endpoints"][0]["politica"] = _cuenta_abierta(condicion={"StringEquals": {"aws:PrincipalAccount": "111111111111"}})


def _rol_inesperado_llama_a_bedrock(e):
    e["cloudtrail"].append({"evento": "InvokeModel", "rol": "semana19-otro", "error": None, "hora": "t"})


@pytest.mark.parametrize("check,dano", [
    ("cifrado", _bucket_sin_la_llave), ("cifrado", _otra_llave_cmk),
    ("publico", _bucket_con_principal_estrella), ("publico", _bucket_sin_bloqueo), ("publico", _lambda_con_url),
    ("publico", _lambda_con_principal_estrella), ("publico", _llave_con_principal_estrella),
    ("publico", _ruta_sin_autorizador), ("publico", _gateway_sin_autorizador), ("publico", _rds_publica),
    ("rds_sin_ip_publica", _rds_publica), ("rds_sin_ip_publica", _rds_con_ip_publica),
    ("rds_sin_ip_publica", _ruta_a_igw),
    ("red", _ruta_a_igw), ("red", _ruta_ipv6_abierta), ("red", _igw_en_la_vpc), ("red", _nat_en_la_vpc),
    ("red", _sg_abierto),
    ("endpoints", _endpoint_abierto), ("endpoints", _endpoint_sin_politica), ("endpoints", _endpoint_de_otra_cuenta),
    ("cloudtrail", _rol_inesperado_llama_a_bedrock),
], ids=lambda x: x if isinstance(x, str) else x.__name__.strip("_"))
def test_cada_check_detecta_su_caso_malo(check, dano):
    e = estado_bueno()
    dano(e)
    assert V.CHECKS[check](e)["veredicto"] == "hallazgo"


@pytest.mark.parametrize("tipo,llave", [
    ("AWS::StepFunctions::StateMachine", "AWS owned key"), ("AWS::S3Vectors::VectorBucket", "SSE-S3"),
    ("AWS::Bedrock::KnowledgeBase", "SSE-S3"), ("AWS::Bedrock::DataSource", "AWS owned key"),
    ("AWS::Lambda::Function", "aws/lambda (AWS managed)"),
])
def test_h10_cerrado_cada_recurso_fuera_de_la_llave_es_hallazgo(tipo, llave):
    """Week 20, activity 6: H10 is fixed in the stacks, so the reasons that excused these types are gone. Any of them
    off the key again is a finding, listed with no reason."""
    e = estado_bueno()
    e["cifrado"].append({"tipo": tipo, "id": "x", "llave": llave})
    r = V.check_cifrado(e)
    assert r["veredicto"] == "hallazgo"
    assert r["otra_llave"] == [{"tipo": tipo, "id": "x", "llave": llave, "cmk": False, "razon": None}]


@pytest.mark.parametrize("grupo", [
    "/aws/lambda/semana19-datos-Cargador29E38F40-AbCdEf",
    "/aws/lambda/semana19-base-CustomVpcRestrictDefaultSGCustomR-XyZ",
    "/aws/lambda/semana19-computo-FuncionAgente1EADB7D9-Q",
    "/semana19/agente",
])
def test_ningun_grupo_de_logs_sin_la_llave_es_conocido(grupo):
    """Week 20, activity 6 (H10): the loader and CDK's security group function write to /semana19/ groups on the key."""
    e = estado_bueno()
    e["cifrado"].append({"tipo": "AWS::Logs::LogGroup", "id": grupo, "llave": "CloudWatch Logs default"})
    assert V.check_cifrado(e)["veredicto"] == "hallazgo"


LLAVE_BOOTSTRAP = f"arn:aws:kms:us-east-1:{CUENTA}:key/0000aaaa-bbbb-cccc-dddd-eeeeffff0000"


@pytest.mark.parametrize("bucket,llave,veredicto", [
    ("cdk-s19-assets-x-us-east-1", LLAVE_BOOTSTRAP, "ok"),
    ("cdk-s19-assets-x-us-east-1", "aws/s3 (AWS managed)", "hallazgo"),
    ("semana19-datos-docs", LLAVE_BOOTSTRAP, "hallazgo"),
])
def test_h14_el_bucket_del_bootstrap_va_en_su_propia_llave_y_solo_el(bucket, llave, veredicto):
    """Week 20, activity 6 (H14): the bootstrap outlives base, so its assets bucket is on the bootstrap's own key
    (alias/cdk-s19-assets-key), not the project key. That key is accepted for that bucket only."""
    e = estado_bueno()
    e["llave_bootstrap"] = {"arn": LLAVE_BOOTSTRAP, "id": LLAVE_BOOTSTRAP.rsplit("/", 1)[1]}
    e["cifrado"].append({"tipo": "AWS::S3::Bucket", "id": bucket, "llave": llave})
    assert V.check_cifrado(e)["veredicto"] == veredicto


LLAVE_ALERTAS = f"arn:aws:kms:us-east-1:{CUENTA}:key/1111bbbb-cccc-dddd-eeee-ffff00001111"
LLAVE_ALERTAS_ID = LLAVE_ALERTAS.rsplit("/", 1)[1]
TOPIC_ALERTAS = f"arn:aws:sns:us-east-1:{CUENTA}:semana19-alertas"


@pytest.mark.parametrize("tipo,ident,llave,veredicto", [
    ("AWS::SNS::Topic", TOPIC_ALERTAS, LLAVE_ALERTAS, "ok"),
    ("AWS::Logs::LogGroup", "/semana19/control/pronostico", LLAVE_ALERTAS, "ok"),
    ("AWS::SNS::Topic", TOPIC_ALERTAS, LLAVE, "ok"),
    ("AWS::SNS::Topic", TOPIC_ALERTAS, LLAVE_BOOTSTRAP, "hallazgo"),
    ("AWS::SNS::Topic", f"arn:aws:sns:us-east-1:{CUENTA}:otro-tema", LLAVE_ALERTAS, "hallazgo"),
    ("AWS::Logs::LogGroup", "/semana19/agente", LLAVE_ALERTAS, "hallazgo"),
    ("AWS::Logs::LogGroup", "/semana19/control/pronostico", "CloudWatch Logs default", "hallazgo"),
    ("AWS::RDS::DBInstance", "semana19-bd", LLAVE_ALERTAS, "hallazgo"),
])
def test_h10_la_llave_de_alertas_solo_cubre_el_topic_y_el_grupo_del_pronostico(tipo, ident, llave, veredicto):
    """Week 20, activity 8 (ADR 0020): the alerts key alias/semana19-alertas encrypts the topic semana19-alertas and
    the forecast log group /semana19/control/pronostico. On any other resource or key it is a finding."""
    e = estado_bueno()
    e["llave_alertas"] = {"arn": LLAVE_ALERTAS, "id": LLAVE_ALERTAS_ID}
    e["cifrado"].append({"tipo": tipo, "id": ident, "llave": llave})
    assert V.check_cifrado(e)["veredicto"] == veredicto


def test_recolectar_lee_la_llave_de_alertas_de_su_alias():
    e = V.recolectar(V.Llamadas(clientes=_clientes()), CUENTA, DESDE)
    assert e["llave_alertas"] == {"arn": LLAVE_ALERTAS, "id": LLAVE_ALERTAS_ID}


def test_la_llave_se_reconoce_por_arn_id_alias_y_arn_del_alias():
    llave = {"arn": LLAVE, "id": LLAVE_ID}
    for valor in (LLAVE, LLAVE_ID, "alias/semana19", f"arn:aws:kms:us-east-1:{CUENTA}:alias/semana19"):
        assert V.es_la_llave(valor, llave), valor
    for valor in (None, "SSE-S3", "alias/aws/s3", f"arn:aws:kms:us-east-1:{CUENTA}:key/otra"):
        assert not V.es_la_llave(valor, llave), valor


def test_el_endpoint_que_no_limita_recursos_se_reporta_sin_fallar():
    r = V.check_endpoints(estado_bueno())
    assert r["veredicto"] == "ok" and r["endpoints"][0]["limita_aws_ResourceAccount"] is False


# ---------- H12: the S3 gateway endpoint limits the resource owner ----------

def _endpoint(tipo, politica):
    return [{"id": "vpce-1", "servicio": "com.amazonaws.us-east-1.s3", "tipo": tipo, "politica": politica}]


def test_h12_endpoint_de_gateway_sin_resource_account_es_hallazgo():
    e = estado_bueno()
    e["endpoints"] = _endpoint("Gateway", LIMITADA)
    r = V.check_endpoints(e)
    assert r["veredicto"] == "hallazgo"
    assert r["malos"] == [{"recurso": "vpce-1",
                           "motivo": "the gateway endpoint policy lacks aws:ResourceAccount for this account"}]
    assert r["endpoints"][0]["limita_aws_ResourceAccount"] is False


def test_h12_endpoint_de_gateway_con_otra_cuenta_es_hallazgo():
    e = estado_bueno()
    e["endpoints"] = _endpoint("Gateway", _politica_de_endpoint(recurso="111111111111"))
    assert V.check_endpoints(e)["veredicto"] == "hallazgo"
    e["endpoints"] = _endpoint("Gateway", _politica_de_endpoint(recurso=CUENTA))
    r = V.check_endpoints(e)
    assert r["veredicto"] == "ok" and r["endpoints"][0]["limita_aws_ResourceAccount"] is True


def test_h12_endpoint_de_interfaz_sin_resource_account_sigue_ok():
    e = estado_bueno()
    e["endpoints"] = _endpoint("Interface", LIMITADA)
    r = V.check_endpoints(e)
    assert r["veredicto"] == "ok" and r["endpoints"][0]["limita_aws_ResourceAccount"] is False


# ---------- H7: Step Functions log delivery (key policy, state machine, delivered events) ----------

def test_h7_una_declaracion_de_entrega_sin_condicion_es_hallazgo():
    e = estado_bueno()
    sin_condicion = _declaracion_de_entrega()
    sin_condicion.pop("Condition")
    e["politicas"][0]["politica"] = _politica_con_entrega(sin_condicion)
    r = V.check_entrega_logs(e)
    assert r["veredicto"] == "hallazgo"
    assert any("aws:SourceAccount" in m["motivo"] for m in r["malos"])
    e["politicas"][0]["politica"] = _politica_con_entrega(_declaracion_de_entrega(), sin_condicion)
    assert V.check_entrega_logs(e)["veredicto"] == "hallazgo"


def test_h7_la_entrega_sin_source_arn_es_hallazgo():
    e = estado_bueno()
    solo_cuenta = _declaracion_de_entrega(Condition={"StringEquals": {"aws:SourceAccount": CUENTA}})
    e["politicas"][0]["politica"] = _politica_con_entrega(solo_cuenta)
    r = V.check_entrega_logs(e)
    assert r["veredicto"] == "hallazgo"
    assert r["declaraciones"][0]["ok"] is False
    assert any("aws:SourceArn" in m["motivo"] for m in r["malos"])
    otra_cuenta = _declaracion_de_entrega(Condition={
        "StringEquals": {"aws:SourceAccount": CUENTA},
        "ArnLike": {"aws:SourceArn": "arn:aws:logs:us-east-1:111111111111:*"}})
    e["politicas"][0]["politica"] = _politica_con_entrega(otra_cuenta)
    assert V.check_entrega_logs(e)["veredicto"] == "hallazgo"
    raro = _declaracion_de_entrega(Condition={
        "StringEquals": {"aws:SourceAccount": CUENTA},
        "ArnLike": {"aws:SourceArn": [f"arn:aws:logs:us-east-1:{CUENTA}:*", 5]}})
    e["politicas"][0]["politica"] = _politica_con_entrega(raro)
    assert V.check_entrega_logs(e)["veredicto"] == "hallazgo"


def test_h7_sin_declaracion_de_entrega_condicionada_es_hallazgo():
    e = estado_bueno()
    e["politicas"][0]["politica"] = _politica_con_entrega()
    r = V.check_entrega_logs(e)
    assert r["veredicto"] == "hallazgo"
    assert [m["motivo"] for m in r["malos"]] == [
        "no conditioned delivery statement for delivery.logs.amazonaws.com in the key policy"]
    e["politicas"] = [{"recurso": "alias/otra", "politica": _cuenta_abierta(
        condicion={"StringEquals": {"aws:SourceAccount": CUENTA}})}]
    assert V.check_entrega_logs(e)["veredicto"] == "hallazgo"
    e["politicas"] = []
    assert V.check_entrega_logs(e)["veredicto"] == "hallazgo"


@pytest.mark.parametrize("dano", [
    lambda e: e["maquinas"][0]["logging"].__setitem__("level", "ERROR"),
    lambda e: e["maquinas"][0]["logging"].__setitem__("includeExecutionData", True),
    lambda e: e["maquinas"][0]["logging"].__setitem__("destinations", [
        {"cloudWatchLogsLogGroup": {"logGroupArn": f"arn:aws:logs:us-east-1:{CUENTA}:log-group:/semana19/computo/otro:*"}}]),
    lambda e: e["maquinas"][0]["logging"].__setitem__("destinations", []),
    lambda e: e.__setitem__("maquinas", []),
], ids=["level", "includeExecutionData", "destination", "destinos-vacios", "maquina-ausente"])
def test_h7_la_maquina_sin_logs_all_es_hallazgo(dano):
    e = estado_bueno()
    dano(e)
    assert V.check_entrega_logs(e)["veredicto"] == "hallazgo"


def test_h7_la_maquina_que_no_se_pudo_describir_es_sin_permiso_y_no_hallazgo():
    e = estado_bueno()
    e["maquinas"] = [{"nombre": "semana19-aprobacion", "leida": False}]
    r = V.check_entrega_logs(e)
    assert r["veredicto"] == "sin_permiso" and r["malos"] == []
    assert r["maquina"] == {"nombre": "semana19-aprobacion", "leida": False}
    assert r["declaraciones"][0]["ok"] is True
    e["politicas"] = []
    assert V.check_entrega_logs(e)["veredicto"] == "hallazgo"


def test_h7_con_la_lista_de_maquinas_denegada_es_sin_permiso():
    e = estado_bueno()
    e["maquinas"] = None
    r = V.check_entrega_logs(e)
    assert r["veredicto"] == "sin_permiso" and r["malos"] == []


def test_h7_maquina_no_leida_en_el_informe_queda_en_sin_permiso():
    e = estado_bueno()
    e["maquinas"] = [{"nombre": "semana19-aprobacion", "leida": False}]
    ll = V.Llamadas(clientes={})
    ll.sin_permiso.append("states:DescribeStateMachine")
    r = V.informe(e, ll, identidad="semana19-lectura", desde=DESDE)
    assert r["veredictos"]["entrega_logs"] == "sin_permiso"
    assert r["veredicto"] == "sin_permiso"


def test_h7_con_eventos_entregados_da_evidencia():
    e = estado_bueno()
    e["entrega_logs"] = {"grupo": "/semana19/computo/aprobacion", "desde_ms": 1000, "eventos": 3,
                         "flujos": [{"nombre": "f1", "eventos": 3, "primero_ms": 1100, "ultimo_ms": 1900}]}
    r = V.check_entrega_logs(e)
    assert r["veredicto"] == "ok" and r["malos"] == []
    assert r["evidencia"]["flujos"][0]["eventos"] == 3 and r["eventos"] == 3
    assert r["declaraciones"] == [{"sid": "DeliveryDeLogsDescifra", "servicio": "delivery.logs.amazonaws.com",
                                   "source_account": [CUENTA], "source_arn": [f"arn:aws:logs:us-east-1:{CUENTA}:*"],
                                   "ok": True}]
    e["maquinas"][0]["logging"]["destinations"][0]["cloudWatchLogsLogGroup"]["logGroupArn"] = \
        DESTINO_APROBACION.removesuffix(":*")
    assert V.check_entrega_logs(e)["veredicto"] == "ok"
    e["politicas"][0]["politica"] = _politica_con_entrega(
        _declaracion_de_entrega(Principal={"Service": ["delivery.logs.amazonaws.com"]}))
    assert V.check_entrega_logs(e)["veredicto"] == "ok"


def test_h7_sin_eventos_desde_la_sonda_es_hallazgo():
    e = estado_bueno()
    e["entrega_logs"] = {"grupo": "/semana19/computo/aprobacion", "desde_ms": 1000, "flujos": [], "eventos": 0}
    r = V.check_entrega_logs(e)
    assert r["veredicto"] == "hallazgo"
    assert r["malos"] == [{"recurso": "/semana19/computo/aprobacion",
                           "motivo": "no log events delivered since the probe"}]


def test_entrega_logs_lee_todos_los_flujos_y_no_guarda_el_texto():
    """lastEventTimestamp is eventually consistent (CloudWatch updates it within about an hour), so it cannot pick the
    streams: a stale or missing value still has its events read and counted; only events since the probe count (one
    without an integer timestamp cannot prove it, so it does not), and a stream with none is read but not listed."""
    desde = datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)
    desde_ms = int(desde.timestamp() * 1000)
    secreto = "texto-de-log-que-no-debe-salir"
    consultas, llamadas, paginas = [], [], [
        {"events": [{"timestamp": desde_ms + 50, "message": secreto}], "nextForwardToken": "token-viejo"},
        {"events": [], "nextForwardToken": "token-viejo"},
        {"events": [{"timestamp": desde_ms - 1, "message": secreto}, {"message": secreto},
                    {"timestamp": str(desde_ms + 60), "message": secreto},
                    {"timestamp": desde_ms + 70, "message": secreto}], "nextForwardToken": "token-sin"},
        {"events": [], "nextForwardToken": "token-sin"},
        {"events": [], "nextForwardToken": "token-vacio"},
        {"events": [], "nextForwardToken": "token-vacio"},
        {"events": [{"timestamp": desde_ms, "message": secreto}], "nextForwardToken": "token-justo"},
        {"events": [], "nextForwardToken": "token-justo"},
        {"events": [{"timestamp": desde_ms + 100, "message": secreto},
                    {"timestamp": desde_ms + 200, "message": secreto}], "nextForwardToken": "token-1"},
        {"events": [{"timestamp": desde_ms + 300, "message": secreto}], "nextForwardToken": "token-1"},
    ]

    class _Logs:
        def get_paginator(self, op):
            assert op == "describe_log_streams"

            def describir(**kw):
                consultas.append(kw)
                return {"logStreams": [{"logStreamName": "viejo", "lastEventTimestamp": desde_ms - 60_000},
                                       {"logStreamName": "sin-sello"},
                                       {"logStreamName": "vacio", "lastEventTimestamp": desde_ms - 1},
                                       {"logStreamName": "justo", "lastEventTimestamp": desde_ms},
                                       {"logStreamName": "reciente", "lastEventTimestamp": desde_ms + 5_000}]}
            return _Paginador(describir)

        def get_log_events(self, **kw):
            llamadas.append(kw)
            return paginas.pop(0)

    r = V._entrega_logs(V.Llamadas(clientes={"logs": _Logs()}), estado_bueno(), desde)
    assert r == {"grupo": "/semana19/computo/aprobacion", "desde_ms": desde_ms, "eventos": 6,
                 "flujos": [{"nombre": "viejo", "eventos": 1, "primero_ms": desde_ms + 50,
                             "ultimo_ms": desde_ms + 50},
                            {"nombre": "sin-sello", "eventos": 1, "primero_ms": desde_ms + 70,
                             "ultimo_ms": desde_ms + 70},
                            {"nombre": "justo", "eventos": 1, "primero_ms": desde_ms, "ultimo_ms": desde_ms},
                            {"nombre": "reciente", "eventos": 3, "primero_ms": desde_ms + 100,
                             "ultimo_ms": desde_ms + 300}]}
    assert paginas == []
    assert consultas == [{"logGroupName": "/semana19/computo/aprobacion", "orderBy": "LastEventTime",
                          "descending": True}]
    assert [c["logStreamName"] for c in llamadas] == ["viejo", "viejo", "sin-sello", "sin-sello", "vacio", "vacio",
                                                      "justo", "justo", "reciente", "reciente"]
    assert all(c["startTime"] == desde_ms and c["startFromHead"] is True for c in llamadas)
    assert "nextToken" not in llamadas[0] and llamadas[1]["nextToken"] == "token-viejo"
    assert llamadas[9]["nextToken"] == "token-1"
    assert secreto not in json.dumps(r)
    otro = estado_bueno()
    otro["maquinas"][0]["logging"]["destinations"][0]["cloudWatchLogsLogGroup"]["logGroupArn"] = \
        f"arn:aws:logs:us-east-1:{CUENTA}:log-group:/semana19/computo/otro:*"
    assert V._grupo_de_entrega(otro) == "/semana19/computo/otro"
    sin_maquina = estado_bueno()
    sin_maquina["maquinas"] = []
    assert V._grupo_de_entrega(sin_maquina) == "/semana19/computo/aprobacion"
    sin_destino = estado_bueno()
    sin_destino["maquinas"][0]["logging"]["destinations"] = [{"cloudWatchLogsLogGroup": {}}]
    assert V._grupo_de_entrega(sin_destino) == "/semana19/computo/aprobacion"
    assert V._resumen_de_flujo("vacio", []) == {"nombre": "vacio", "eventos": 0, "primero_ms": None,
                                                "ultimo_ms": None}
    assert V._resumen_de_flujo("sin-sellos", [{"message": secreto}]) == {
        "nombre": "sin-sellos", "eventos": 1, "primero_ms": None, "ultimo_ms": None}


def test_un_booleano_no_es_un_sello_de_entrega():
    assert not V._desde_la_sonda({"timestamp": True}, 0)


def test_entrega_logs_denegado_no_finge_cero_eventos():
    c, s = _stub("logs")
    s.add_client_error("describe_log_streams", service_error_code="AccessDenied", http_status_code=403)
    ll = V.Llamadas(clientes={"logs": c})
    assert V._entrega_logs(ll, estado_bueno(), DESDE) is None
    assert ll.sin_permiso == ["logs:DescribeLogStreams"]
    c2, s2 = _stub("logs")
    s2.add_response("describe_log_streams", {"logStreams": [
        {"logStreamName": "f", "lastEventTimestamp": int(DESDE.timestamp() * 1000) + 1}]})
    s2.add_client_error("get_log_events", service_error_code="AccessDenied", http_status_code=403)
    ll2 = V.Llamadas(clientes={"logs": c2})
    assert V._entrega_logs(ll2, estado_bueno(), DESDE) is None
    assert ll2.sin_permiso == ["logs:GetLogEvents"]
    c3, s3 = _stub("logs")
    s3.add_response("describe_log_streams", {"logStreams": [{"logStreamName": "sin-sello"}]})
    s3.add_client_error("get_log_events", service_error_code="AccessDenied", http_status_code=403)
    ll3 = V.Llamadas(clientes={"logs": c3})
    assert V._entrega_logs(ll3, estado_bueno(), DESDE) is None
    assert ll3.sin_permiso == ["logs:GetLogEvents"]


def test_entrega_logs_sin_grupo_es_cero_eventos():
    c, s = _stub("logs")
    s.add_client_error("describe_log_streams", service_error_code="ResourceNotFoundException",
                       http_status_code=400)
    r = V._entrega_logs(V.Llamadas(clientes={"logs": c}), estado_bueno(), DESDE)
    assert r == {"grupo": "/semana19/computo/aprobacion", "desde_ms": int(DESDE.timestamp() * 1000),
                 "flujos": [], "eventos": 0}
    c2, s2 = _stub("logs")
    s2.add_client_error("describe_log_streams", service_error_code="InternalError", http_status_code=500)
    with pytest.raises(Exception):
        V._entrega_logs(V.Llamadas(clientes={"logs": c2}), estado_bueno(), DESDE)


@pytest.mark.parametrize("texto", ["2026-12-21T17:00:00Z", "2026-12-21T17:00:00+00:00", "2026-12-21T11:00:00-06:00"])
def test_fecha_iso_normaliza_a_utc(texto):
    fecha = V._fecha_iso(texto)
    assert fecha == datetime(2026, 12, 21, 17, tzinfo=timezone.utc)
    assert fecha.tzinfo is timezone.utc
    assert V._fecha_iso(None) is None


@pytest.mark.parametrize("opcion", ["--desde", "--entrega-desde", "--since", "--delivery-since"])
@pytest.mark.parametrize("texto", ["2026-12-21T17:00:00", "2026-12-21 11:00", "2026-12-21", "", "no-iso",
                                    "0001-01-01T00:00:00+01:00"])
def test_fecha_iso_rechaza_una_fecha_sin_zona(opcion, texto, monkeypatch, capsys):
    def sin_aws(**kw):
        pytest.fail("AWS session created before date validation")

    monkeypatch.setattr(boto3, "Session", sin_aws)
    with pytest.raises(SystemExit) as error:
        V.main([opcion, texto])
    assert error.value.code == 2
    mensaje = capsys.readouterr().err
    assert opcion in mensaje and "ISO 8601" in mensaje and "Z" in mensaje and "offset" in mensaje


def test_guardrail_sin_id_en_la_respuesta_usa_el_id_fisico_y_sin_pii_es_vacio():
    assert V._guardrail({}, "gr-fisico") == {"id": "gr-fisico", "pii": []}
    assert V._guardrail({"guardrailId": "gr-api", "sensitiveInformationPolicy": {}}, "gr-fisico") == {
        "id": "gr-api", "pii": []}


def test_guardrail_lee_la_forma_de_get_guardrail_y_no_la_de_create_guardrail():
    """GetGuardrail answers sensitiveInformationPolicy.piiEntities (botocore's GuardrailSensitiveInformationPolicy);
    sensitiveInformationPolicyConfig.piiEntitiesConfig is the CreateGuardrail request and never comes back, so it
    must not be read as the deployed filters. Only type and action are kept."""
    respuesta = {"guardrailId": "gr-api", "sensitiveInformationPolicy": {"piiEntities": [
        {"type": "EMAIL", "action": "ANONYMIZE", "inputAction": "ANONYMIZE", "outputAction": "NONE",
         "inputEnabled": True, "outputEnabled": False}]}}
    assert V._guardrail(respuesta, "gr-fisico") == {"id": "gr-api", "pii": [{"type": "EMAIL", "action": "ANONYMIZE"}]}
    forma_de_peticion = {"guardrailId": "gr-api", "sensitiveInformationPolicyConfig": {"piiEntitiesConfig": [
        {"type": "EMAIL", "action": "ANONYMIZE"}]}}
    assert V._guardrail(forma_de_peticion, "gr-fisico") == {"id": "gr-api", "pii": []}


def test_maquinas_toma_el_nombre_del_listado_y_no_guarda_otra_configuracion():
    sf = _Falso({"list_state_machines": {"stateMachines": [{"stateMachineArn": "arn:sm", "name": "m1"}]},
                 "describe_state_machine": {"loggingConfiguration": {"level": "ALL"},
                                            "tracingConfiguration": {"enabled": False},
                                            "encryptionConfiguration": {"type": "AWS_OWNED_KEY"}}})
    e = {"maquinas": []}
    V._maquinas(V.Llamadas(clientes={"stepfunctions": sf}), e)
    assert e["maquinas"] == [{"nombre": "m1", "logging": {"level": "ALL"}, "trazado": {"enabled": False}}]


def test_maquinas_con_descripcion_denegada_por_kms_se_marca_como_no_leida():
    c, s = _stub("stepfunctions")
    s.add_response("list_state_machines", {"stateMachines": [
        {"stateMachineArn": "arn:sm", "name": "m1", "type": "STANDARD", "creationDate": DESDE}]})
    s.add_client_error("describe_state_machine", service_error_code="KmsAccessDeniedException",
                       http_status_code=400, expected_params={"stateMachineArn": "arn:sm"})
    ll = V.Llamadas(clientes={"stepfunctions": c})
    e = {"maquinas": []}
    V._maquinas(ll, e)
    assert e["maquinas"] == [{"nombre": "m1", "leida": False}]
    assert ll.sin_permiso == ["states:DescribeStateMachine"]


def test_maquinas_con_el_listado_denegado_queda_en_none():
    c, s = _stub("stepfunctions")
    s.add_client_error("list_state_machines", service_error_code="AccessDeniedException", http_status_code=400)
    ll = V.Llamadas(clientes={"stepfunctions": c})
    e = {"maquinas": []}
    V._maquinas(ll, e)
    assert e["maquinas"] is None
    assert ll.sin_permiso == ["states:ListStateMachines"]


def test_ayuda_explica_el_proposito_y_las_zonas(capsys):
    with pytest.raises(SystemExit) as error:
        V.main(["--help"])
    assert error.value.code == 0
    ayuda = " ".join(capsys.readouterr().out.split())
    assert "read-only checks of the deployed stack" in ayuda and "Z or offset" in ayuda


def test_main_pasa_entrega_desde_a_recolectar_y_escribe_el_informe(tmp_path, monkeypatch, capsys):
    class _Sts:
        def get_caller_identity(self, **kw):
            return {"Arn": f"arn:aws:sts::{CUENTA}:assumed-role/semana19-lectura/x", "Account": CUENTA}

    class _Sesion:
        def __init__(self, profile_name, region_name):
            assert profile_name == "semana19-lectura" and region_name == "us-east-1"

        def client(self, servicio, region_name=None):
            assert servicio == "sts"
            return _Sts()

    boto3_falso = types.ModuleType("boto3")
    boto3_falso.Session = _Sesion
    monkeypatch.setitem(sys.modules, "boto3", boto3_falso)
    visto = {}

    def recolectar_falso(ll, cuenta, desde, entrega_desde=None):
        visto.update(cuenta=cuenta, desde=desde, entrega_desde=entrega_desde)
        return estado_bueno()

    monkeypatch.setattr(V, "recolectar", recolectar_falso)
    salida = tmp_path / "verificacion.json"
    codigo = V.main(["--desde", "2026-12-20T10:00:00Z", "--entrega-desde", "2026-12-20T11:30:00Z",
                     "--salida", str(salida)])
    assert codigo == 0
    assert visto == {"cuenta": CUENTA, "desde": datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc),
                     "entrega_desde": datetime(2026, 12, 20, 11, 30, tzinfo=timezone.utc)}
    r = json.loads(salida.read_text())
    assert r["veredicto"] == "ok" and r["identidad"] == "semana19-lectura"
    assert r["veredictos"] == {n: "ok" for n in V.CHECKS} and r["guardrail"]["id"] == "gr1"
    assert CUENTA not in salida.read_text()
    visto.clear()
    antes = datetime.now(timezone.utc)
    salida2 = tmp_path / "verificacion-sin-desde.json"
    assert V.main(["--salida", str(salida2)]) == 0
    despues = datetime.now(timezone.utc)
    assert visto["cuenta"] == CUENTA and visto["entrega_desde"] is None
    assert visto["desde"].tzinfo == timezone.utc
    assert antes - timedelta(hours=24) <= visto["desde"] <= despues - timedelta(hours=24)

    capsys.readouterr()
    resumen = {"veredictos": {"cifrado": "hallazgo"}, "veredicto": "hallazgo", "sin_permiso": ["operación"]}
    monkeypatch.setattr(V, "informe", lambda *args, **kwargs: resumen)
    anidada = tmp_path / "resultados" / "seguridad" / "informe.json"
    assert V.main(["--since", "2026-12-21T11:00:00-06:00", "--delivery-since", "2026-12-21T17:00:00+00:00",
                   "--output", str(anidada)]) == 1
    assert visto["desde"] == visto["entrega_desde"] == datetime(2026, 12, 21, 17, tzinfo=timezone.utc)
    for texto in (anidada.read_text(), capsys.readouterr().out):
        assert "operación" in texto and json.loads(texto) == resumen


def test_sin_llamadas_de_runtime_no_es_ok_y_los_eventos_de_datos_se_dicen_no_visibles():
    e = estado_bueno()
    e["cloudtrail"] = [{"evento": "GetGuardrail", "rol": "semana19-lectura", "error": None, "hora": "t"}]
    r = V.check_cloudtrail(e)
    assert r["veredicto"] == "sin_eventos"
    assert set(r["no_visibles"]) == {"ApplyGuardrail", "Retrieve", "RetrieveAndGenerate", "InvokeAgent", "InvokeGateway"}


# ---------- read-only access ----------

def test_solo_lectura_rechaza_toda_operacion_que_no_lee():
    c = V.SoloLectura(_cliente("s3"))
    for op in ("put_bucket_policy", "delete_bucket", "create_bucket", "put_public_access_block"):
        with pytest.raises(PermissionError):
            getattr(c, op)
    with pytest.raises(PermissionError):
        c.get_paginator("delete_objects")
    assert callable(c.get_bucket_encryption) and callable(c.list_buckets)


def test_solo_lectura_bloquea_filter_log_events_y_permite_describe_y_get():
    c = V.SoloLectura(_cliente("logs"))
    with pytest.raises(PermissionError):
        c.filter_log_events
    with pytest.raises(PermissionError):
        c.get_paginator("filter_log_events")
    assert callable(c.describe_log_streams) and callable(c.get_log_events)


def test_una_llamada_denegada_queda_como_sin_permiso_con_su_operacion():
    c, s = _stub("s3")
    s.add_client_error("get_bucket_encryption", service_error_code="AccessDenied", http_status_code=403)
    ll = V.Llamadas(clientes={"s3": c})
    assert V.cifrado_de_bucket(ll, "b") is None
    assert ll.sin_permiso == ["s3:GetBucketEncryption"]


def test_un_error_que_no_es_permiso_ni_ausencia_se_propaga():
    c, s = _stub("s3")
    s.add_client_error("get_bucket_encryption", service_error_code="InternalError", http_status_code=500)
    with pytest.raises(Exception):
        V.cifrado_de_bucket(V.Llamadas(clientes={"s3": c}), "b")


def test_una_llamada_denegada_por_kms_queda_como_sin_permiso():
    c, s = _stub("stepfunctions")
    s.add_client_error("describe_state_machine", service_error_code="KmsAccessDeniedException",
                       http_status_code=400, expected_params={"stateMachineArn": "arn:sm"})
    ll = V.Llamadas(clientes={"stepfunctions": c})
    assert ll("stepfunctions", "describe_state_machine", stateMachineArn="arn:sm") is None
    assert ll.sin_permiso == ["states:DescribeStateMachine"]


@pytest.mark.parametrize("codigo", ["KmsInvalidStateException", "KmsThrottlingException", "InternalError"])
def test_un_error_de_kms_que_no_es_denegado_se_propaga(codigo):
    c, s = _stub("stepfunctions")
    s.add_client_error("describe_state_machine", service_error_code=codigo, http_status_code=400)
    ll = V.Llamadas(clientes={"stepfunctions": c})
    with pytest.raises(ClientError):
        ll("stepfunctions", "describe_state_machine", stateMachineArn="arn:sm")
    assert ll.sin_permiso == []


def test_el_informe_redacta_la_cuenta_y_baja_el_veredicto_si_hubo_llamadas_denegadas():
    ll = V.Llamadas(clientes={})
    ll.sin_permiso.append("bedrock:GetGuardrail")
    r = V.informe(estado_bueno(), ll, identidad="semana19-lectura", desde=DESDE)
    assert r["veredictos"] == {n: "ok" for n in V.CHECKS} and r["veredicto"] == "sin_permiso"
    assert r["recursos_por_tipo"] == {"AWS::S3::Bucket": 1}
    assert CUENTA not in json.dumps(r)
    sin_recursos = estado_bueno()
    sin_recursos["recursos"] = None
    r2 = V.informe(sin_recursos, V.Llamadas(clientes={}), identidad="semana19-lectura", desde=DESDE)
    assert r2["veredictos"] == {n: "sin_permiso" for n in V.CHECKS}
    assert r2["recursos_por_tipo"] == {} and r2["veredicto"] == "sin_permiso"


# ---------- collectors with Stubber: the bad case is detected from AWS's own responses ----------

def test_bucket_sin_la_llave_desde_s3():
    c, s = _stub("s3")
    s.add_response("get_bucket_encryption", {"ServerSideEncryptionConfiguration": {"Rules": [
        {"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]}}, {"Bucket": "b"})
    s.add_response("get_bucket_encryption", {"ServerSideEncryptionConfiguration": {"Rules": [
        {"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "aws:kms", "KMSMasterKeyID": LLAVE}}]}}, {"Bucket": "c"})
    ll = V.Llamadas(clientes={"s3": c})
    e = estado_bueno()
    e["cifrado"] = [V.cifrado_de_bucket(ll, "b"), V.cifrado_de_bucket(ll, "c")]
    r = V.check_cifrado(e)
    assert r["veredicto"] == "hallazgo" and [x["id"] for x in r["otra_llave"]] == ["b"]
    assert r["otra_llave"][0]["llave"] == "SSE-S3"


def test_bucket_con_principal_estrella_desde_s3():
    c, s = _stub("s3")
    s.add_response("get_public_access_block", {"PublicAccessBlockConfiguration": {
        "BlockPublicAcls": True, "IgnorePublicAcls": True, "BlockPublicPolicy": True, "RestrictPublicBuckets": True}},
        {"Bucket": "b"})
    s.add_response("get_bucket_policy", {"Policy": _cuenta_abierta()}, {"Bucket": "b"})
    s.add_response("get_bucket_policy_status", {"PolicyStatus": {"IsPublic": True}}, {"Bucket": "b"})
    e = estado_bueno()
    e["buckets"] = [V.publico_de_bucket(V.Llamadas(clientes={"s3": c}), "b")]
    motivos = {m["motivo"] for m in V.check_publico(e)["publicos"]}
    assert motivos == {"S3 reports the bucket policy as public", "bucket policy: Allow with Principal * and no condition"}


def test_bucket_sin_politica_ni_bloqueo_desde_s3():
    c, s = _stub("s3")
    s.add_client_error("get_public_access_block", service_error_code="NoSuchPublicAccessBlockConfiguration",
                       http_status_code=404)
    s.add_client_error("get_bucket_policy", service_error_code="NoSuchBucketPolicy", http_status_code=404)
    s.add_client_error("get_bucket_policy_status", service_error_code="NoSuchBucketPolicy", http_status_code=404)
    b = V.publico_de_bucket(V.Llamadas(clientes={"s3": c}), "b")
    assert b == {"id": "b", "bloqueo_publico": {}, "politica": None, "es_publico": False, "leido": True}
    e = estado_bueno()
    e["buckets"] = [b]
    assert V.check_publico(e)["veredicto"] == "hallazgo"


def _red_desde_ec2(*, rutas, igw=(), sg_entrada=(), politica=LIMITADA, ip_publica=None):
    c, s = _stub("ec2")
    tabla = {"RouteTableId": "rtb-1", "VpcId": "vpc-1", "Routes": [{"DestinationCidrBlock": "10.0.0.0/16",
                                                                    "GatewayId": "local"}, *rutas],
             "Associations": [{"SubnetId": "subnet-a", "RouteTableId": "rtb-1"}]}
    principal = {"RouteTableId": "rtb-0", "VpcId": "vpc-1", "Routes": [], "Associations": [{"Main": True}]}
    s.add_response("describe_route_tables", {"RouteTables": [principal]})
    s.add_response("describe_route_tables", {"RouteTables": [principal, tabla]})
    s.add_response("describe_internet_gateways", {"InternetGateways": [{"InternetGatewayId": g} for g in igw]})
    s.add_response("describe_nat_gateways", {"NatGateways": []})
    s.add_response("describe_security_groups", {"SecurityGroups": [{
        "GroupId": "sg-1", "GroupName": "semana19-x", "IpPermissions": [
            {"IpProtocol": "tcp", "FromPort": 443, "ToPort": 443, "IpRanges": [{"CidrIp": x} for x in sg_entrada]}]}]})
    s.add_response("describe_vpc_endpoints", {"VpcEndpoints": [{
        "VpcEndpointId": "vpce-1", "ServiceName": "com.amazonaws.us-east-1.logs", "VpcEndpointType": "Interface",
        **({"PolicyDocument": politica} if politica else {})}]})
    s.add_response("describe_network_interfaces", {"NetworkInterfaces": [{
        "NetworkInterfaceId": "eni-1", **({"Association": {"PublicIp": ip_publica}} if ip_publica else {})}]})
    e = estado_bueno()
    for k in ("subredes", "igw", "nat", "grupos", "endpoints", "interfaces_rds"):
        e[k] = {} if k == "subredes" else []
    V._red(V.Llamadas(clientes={"ec2": c}), e, [{"tipo": "AWS::EC2::VPC", "fisico": "vpc-1", "logico": "Vpc",
                                                  "stack": "semana19-base"}])
    s.assert_no_pending_responses()
    return e


def test_red_buena_desde_ec2():
    e = _red_desde_ec2(rutas=[{"DestinationPrefixListId": "pl-63a5400a", "GatewayId": "vpce-s3"}])
    assert [V.CHECKS[n](e)["veredicto"] for n in ("red", "endpoints", "rds_sin_ip_publica")] == ["ok", "ok", "ok"]


@pytest.mark.parametrize("kw,check", [
    ({"rutas": [{"DestinationCidrBlock": "0.0.0.0/0", "GatewayId": "igw-1"}]}, "red"),
    ({"rutas": [{"DestinationCidrBlock": "0.0.0.0/0", "NatGatewayId": "nat-1"}]}, "red"),
    ({"rutas": [], "igw": ["igw-1"]}, "red"),
    ({"rutas": [], "sg_entrada": ["0.0.0.0/0"]}, "red"),
    ({"rutas": [], "politica": _cuenta_abierta()}, "endpoints"),
    ({"rutas": [], "politica": None}, "endpoints"),
    ({"rutas": [], "ip_publica": "203.0.113.10"}, "rds_sin_ip_publica"),
], ids=["ruta-igw", "ruta-nat", "igw", "sg-abierto", "endpoint-abierto", "endpoint-sin-politica", "rds-ip-publica"])
def test_red_mala_desde_ec2(kw, check):
    assert V.CHECKS[check](_red_desde_ec2(**kw))["veredicto"] == "hallazgo"


def _evento(nombre, rol):
    return {"EventName": nombre, "CloudTrailEvent": json.dumps({
        "eventName": nombre, "eventTime": "2026-11-22T10:00:00Z",
        "userIdentity": {"type": "AssumedRole", "sessionContext": {"sessionIssuer": {"userName": rol}}}})}


def test_cloudtrail_agrupa_por_evento_y_rol_y_detecta_un_rol_inesperado():
    c, s = _stub("cloudtrail")
    s.add_response("lookup_events", {"Events": [_evento("Converse", "semana19-computo-FuncionAgenteServiceRole-X"),
                                                _evento("Converse", "semana19-computo-FuncionAgenteServiceRole-X"),
                                                _evento("InvokeModel", "intruso"),
                                                _evento("GetGuardrail", "semana19-lectura")]},
                   {"LookupAttributes": [{"AttributeKey": "EventSource", "AttributeValue": "bedrock.amazonaws.com"}],
                    "StartTime": DESDE})
    e = estado_bueno()
    V._cloudtrail(V.Llamadas(clientes={"cloudtrail": c}), e, [
        {"tipo": "AWS::IAM::Role", "logico": "FuncionAgenteServiceRole7F9E6BDA",
         "fisico": "semana19-computo-FuncionAgenteServiceRole-X", "stack": "semana19-computo"}], DESDE)
    r = V.check_cloudtrail(e)
    assert r["veredicto"] == "hallazgo" and r["roles_inesperados"] == ["intruso"]
    assert r["runtime_por_evento_y_rol"] == [
        {"evento": "Converse", "rol": "semana19-computo-FuncionAgenteServiceRole-X", "n": 2},
        {"evento": "InvokeModel", "rol": "intruso", "n": 1}]
    assert r["plano_de_control"] == [{"evento": "GetGuardrail", "rol": "semana19-lectura", "n": 1}]


def test_el_estado_bueno_no_cambia_al_correr_los_checks():
    e = estado_bueno()
    antes = copy.deepcopy(e)
    for f in V.CHECKS.values():
        f(e)
    assert e == antes


# ---------- recolectar end to end, with canned responses (one per read operation) ----------

class _Paginador:
    def __init__(self, respuesta):
        self._r = respuesta

    def paginate(self, **kw):
        return [self._r(**kw) if callable(self._r) else self._r]


class _Falso:
    """Answers each read operation from a dict; an operation not in the dict fails the test."""

    def __init__(self, respuestas):
        self._r = respuestas

    def __getattr__(self, op):
        if op not in self._r:
            raise AssertionError(f"unexpected call {op}")
        r = self._r[op]
        return lambda **kw: r(**kw) if callable(r) else r

    def get_paginator(self, op):
        return _Paginador(self._r[op])


VB_ARN = f"arn:aws:s3vectors:us-east-1:{CUENTA}:bucket/semana19-kb"
RECURSOS = [
    ("semana19-datos", "DocsKb", "AWS::S3::Bucket", "semana19-datos-docs"),
    ("semana19-datos", "PostgreSQL", "AWS::RDS::DBInstance", "semana19-bd"),
    ("semana19-datos", "VectoresKb", "AWS::S3Vectors::VectorBucket", VB_ARN),
    ("semana19-datos", "KbLegado", "AWS::Bedrock::KnowledgeBase", "KB1"),
    ("semana19-datos", "Secreto", "AWS::SecretsManager::Secret", "arn:secret"),
    ("semana19-computo", "LogsAgente", "AWS::Logs::LogGroup", "/semana19/agente"),
    ("semana19-computo", "Aprobacion", "AWS::StepFunctions::StateMachine", "arn:sm"),
    ("semana19-computo", "Tokens", "AWS::DynamoDB::Table", "semana19-tokens"),
    ("semana19-computo", "FuncionAgente", "AWS::Lambda::Function", "semana19-agente"),
    ("semana19-computo", "FuncionAgenteServiceRole7F", "AWS::IAM::Role", "semana19-computo-FuncionAgenteServiceRole-X"),
    ("semana19-computo", "Api", "AWS::ApiGatewayV2::Api", "a1"),
    ("semana19-ia", "Guardrail", "AWS::CloudFormation::CustomResource", "gr1"),
    ("semana19-ia", "PromptES", "AWS::Bedrock::Prompt", "arn:prompt"),
    ("semana19-gateway", "Gateway", "AWS::BedrockAgentCore::Gateway", "gw1"),
    ("semana19-base", "Vpc", "AWS::EC2::VPC", "vpc-1"),
]


LLAVES_POR_ALIAS = {"alias/semana19": (LLAVE, LLAVE_ID), "alias/cdk-s19-assets-key": (LLAVE_BOOTSTRAP, "b"),
                    "alias/semana19-alertas": (LLAVE_ALERTAS, LLAVE_ALERTAS_ID)}


def _describe_key(KeyId):
    arn, kid = LLAVES_POR_ALIAS[KeyId]
    return {"KeyMetadata": {"Arn": arn, "KeyId": kid}}


def _clientes():
    kms = {"Encryption": {"SSEAlgorithm": "aws:kms", "KMSMasterKeyID": LLAVE}}
    return {
        "cloudformation": _Falso({
            "list_stacks": {"StackSummaries": [{"StackName": s, "StackStatus": "CREATE_COMPLETE"}
                                               for s in sorted({r[0] for r in RECURSOS})] +
                            [{"StackName": "CDKToolkit", "StackStatus": "CREATE_COMPLETE"}]},
            "list_stack_resources": lambda StackName: {"StackResourceSummaries": [
                {"LogicalResourceId": lo, "ResourceType": t, "PhysicalResourceId": f} for s, lo, t, f in RECURSOS
                if s == StackName]}}),
        "kms": _Falso({"describe_key": _describe_key,
                       "get_key_policy": {"Policy": json.dumps(POLITICA_DE_LLAVE)}}),
        "s3": _Falso({
            "get_bucket_encryption": {"ServerSideEncryptionConfiguration": {"Rules": [
                {"ApplyServerSideEncryptionByDefault": kms["Encryption"]}]}},
            "get_public_access_block": {"PublicAccessBlockConfiguration": {
                "BlockPublicAcls": True, "IgnorePublicAcls": True, "BlockPublicPolicy": True, "RestrictPublicBuckets": True}},
            "get_bucket_policy": {"Policy": json.dumps({"Statement": []})},
            "get_bucket_policy_status": {"PolicyStatus": {"IsPublic": False}}}),
        "logs": _Falso({"describe_log_groups": lambda logGroupNamePrefix: {"logGroups": [
            {"logGroupName": "/semana19/agente", "kmsKeyId": LLAVE}] if logGroupNamePrefix == "/semana19/agente" else [
            {"logGroupName": "/aws/lambda/semana19-agente"}]},
            "describe_log_streams": {"logStreams": [
                {"logStreamName": "flujo-1", "lastEventTimestamp": int(DESDE.timestamp() * 1000) + 1_000}]},
            "get_log_events": {"events": [{"timestamp": int(DESDE.timestamp() * 1000) + 1_500, "message": "m"}]}}),
        "rds": _Falso({"describe_db_instances": {"DBInstances": [{
            "StorageEncrypted": True, "KmsKeyId": LLAVE, "PubliclyAccessible": False,
            "DBSubnetGroup": {"VpcId": "vpc-1", "Subnets": [{"SubnetIdentifier": "subnet-a"}]}}]}}),
        "stepfunctions": _Falso({
            "describe_state_machine": {
                "name": "semana19-aprobacion", "encryptionConfiguration": {"type": "AWS_OWNED_KEY"},
                "loggingConfiguration": {"level": "ALL", "includeExecutionData": False, "destinations": [
                    {"cloudWatchLogsLogGroup": {"logGroupArn": DESTINO_APROBACION}}]},
                "tracingConfiguration": {"enabled": False}},
            "list_state_machines": {"stateMachines": [{"stateMachineArn": "arn:sm",
                                                       "name": "semana19-aprobacion"}]}}),
        "dynamodb": _Falso({"describe_table": {"Table": {"SSEDescription": {"Status": "ENABLED", "SSEType": "KMS",
                                                                             "KMSMasterKeyArn": LLAVE}}}}),
        "bedrock": _Falso({"get_guardrail": {
            "guardrailId": "gr1", "kmsKeyArn": LLAVE,
            "sensitiveInformationPolicy": {"piiEntities": [
                {"type": "EMAIL", "action": "ANONYMIZE", "inputAction": "ANONYMIZE", "outputAction": "ANONYMIZE",
                 "inputEnabled": True, "outputEnabled": True},
                {"type": "US_SOCIAL_SECURITY_NUMBER", "action": "BLOCK", "inputAction": "BLOCK",
                 "outputAction": "BLOCK", "inputEnabled": True, "outputEnabled": True}]}}}),
        "bedrock-agent": _Falso({
            "get_knowledge_base": {"knowledgeBase": {"storageConfiguration": {
                "type": "S3_VECTORS", "s3VectorsConfiguration": {"vectorBucketArn": VB_ARN}}}},
            "list_data_sources": {"dataSourceSummaries": [{"dataSourceId": "DS1"}]},
            "get_data_source": {"dataSource": {}},
            "get_prompt": {"customerEncryptionKeyArn": LLAVE}}),
        "s3vectors": _Falso({"get_vector_bucket": {"vectorBucket": {"encryptionConfiguration": {"sseType": "AES256"}}}}),
        "secretsmanager": _Falso({"describe_secret": {"KmsKeyId": LLAVE}, "get_resource_policy": {}}),
        "bedrock-agentcore-control": _Falso({"get_gateway": {"gatewayId": "gw1", "kmsKeyArn": LLAVE,
                                                             "authorizerType": "CUSTOM_JWT"}}),
        "lambda": _Falso({
            "get_function_configuration": {"Environment": {"Variables": {"TABLA": "t"}}},
            "list_function_url_configs": {"FunctionUrlConfigs": []},
            "get_policy": {"Policy": json.dumps({"Statement": []})}}),
        "apigatewayv2": _Falso({"get_routes": {"Items": [{"RouteKey": "POST /consultas", "AuthorizationType": "JWT"}]}}),
        "ec2": _Falso({
            "describe_route_tables": {"RouteTables": [{"RouteTableId": "rtb-1", "Routes": [
                {"DestinationCidrBlock": "10.0.0.0/16", "GatewayId": "local"}],
                "Associations": [{"SubnetId": "subnet-a", "Main": True}]}]},
            "describe_internet_gateways": {"InternetGateways": []},
            "describe_nat_gateways": {"NatGateways": []},
            "describe_security_groups": {"SecurityGroups": [{"GroupId": "sg-1", "IpPermissions": []}]},
            "describe_vpc_endpoints": {"VpcEndpoints": [{"VpcEndpointId": "vpce-1", "ServiceName": "logs",
                                                         "PolicyDocument": LIMITADA}]},
            "describe_network_interfaces": {"NetworkInterfaces": [{"NetworkInterfaceId": "eni-1"}]}}),
        "cloudtrail": _Falso({"lookup_events": {"Events": [_evento("Converse",
                                                                   "semana19-computo-FuncionAgenteServiceRole-X")]}}),
    }


def test_recolectar_de_punta_a_punta_con_respuestas_fijas():
    """The canned stack is the week 19 deploy, before H10 was fixed: every resource off the key is a finding with no
    reason (week 20, activity 6 removed the excuses), and so is a log group Lambda created outside CloudFormation."""
    ll = V.Llamadas(clientes=_clientes())
    e = V.recolectar(ll, CUENTA, DESDE)
    r = V.informe(e, ll, identidad="semana19-lectura", desde=DESDE)
    assert r["veredictos"] == {"cifrado": "hallazgo", "publico": "ok", "rds_sin_ip_publica": "ok", "red": "ok",
                               "endpoints": "ok", "cloudtrail": "ok", "entrega_logs": "ok"}
    assert r["guardrail"] == {"id": "gr1", "pii": [{"type": "EMAIL", "action": "ANONYMIZE"},
                                                   {"type": "US_SOCIAL_SECURITY_NUMBER", "action": "BLOCK"}]}
    assert r["sin_permiso"] == []
    otras = {(x["tipo"], x["llave"], x["razon"] is not None) for x in r["checks"]["cifrado"]["otra_llave"]}
    assert otras == {("AWS::StepFunctions::StateMachine", "AWS owned key", False),
                     ("AWS::S3Vectors::VectorBucket", "SSE-S3", False),
                     ("AWS::Bedrock::KnowledgeBase", "SSE-S3", False),
                     ("AWS::Bedrock::DataSource", "AWS owned key", False),
                     ("AWS::Lambda::Function", "aws/lambda (AWS managed)", False),
                     ("AWS::Logs::LogGroup", "CloudWatch Logs default", False)}
    assert r["checks"]["cifrado"]["recursos"] == 14
    assert CUENTA not in json.dumps(r)


def test_recolectar_guarda_los_filtros_pii_del_guardrail():
    ll = V.Llamadas(clientes=_clientes())
    e = V.recolectar(ll, CUENTA, DESDE)
    assert e["guardrail"] == {"id": "gr1", "pii": [{"type": "EMAIL", "action": "ANONYMIZE"},
                                                   {"type": "US_SOCIAL_SECURITY_NUMBER", "action": "BLOCK"}]}
    assert V.informe(e, ll, identidad="semana19-lectura", desde=DESDE)["guardrail"] == e["guardrail"]


def test_recolectar_con_describe_state_machine_denegado_por_kms_lo_cuenta_como_sin_permiso():
    c, s = _stub("stepfunctions")
    s.add_client_error("describe_state_machine", service_error_code="KmsAccessDeniedException",
                       http_status_code=400, expected_params={"stateMachineArn": "arn:sm"})
    s.add_response("list_state_machines", {"stateMachines": [
        {"stateMachineArn": "arn:sm", "name": "semana19-aprobacion", "type": "STANDARD", "creationDate": DESDE}]})
    s.add_client_error("describe_state_machine", service_error_code="KmsAccessDeniedException",
                       http_status_code=400, expected_params={"stateMachineArn": "arn:sm"})
    clientes = _clientes()
    clientes["stepfunctions"] = c
    ll = V.Llamadas(clientes=clientes)
    e = V.recolectar(ll, CUENTA, DESDE)
    r = V.informe(e, ll, identidad="semana19-lectura", desde=DESDE)
    s.assert_no_pending_responses()
    assert r["veredictos"]["entrega_logs"] == "sin_permiso"
    assert r["sin_permiso"] == ["states:DescribeStateMachine"]
    assert r["checks"]["entrega_logs"]["malos"] == []
    assert "AWS::StepFunctions::StateMachine" not in r["checks"]["cifrado"]["por_tipo"]
    assert CUENTA not in json.dumps(r)


def _clientes_kb(s3_vectors_config: dict) -> dict:
    clientes = _clientes()
    clientes["bedrock-agent"] = _Falso({
        "get_knowledge_base": {"knowledgeBase": {"storageConfiguration": {
            "type": "S3_VECTORS", "s3VectorsConfiguration": s3_vectors_config}}},
        "list_data_sources": {"dataSourceSummaries": [{"dataSourceId": "DS1"}]},
        "get_data_source": {"dataSource": {}},
        "get_prompt": {"customerEncryptionKeyArn": LLAVE}})
    clientes["s3vectors"] = _Falso({"get_vector_bucket": {"vectorBucket": {
        "encryptionConfiguration": {"sseType": "aws:kms", "kmsKeyArn": LLAVE}}}})
    return clientes


def test_la_kb_resuelve_su_vector_bucket_por_index_arn_cuando_la_api_no_da_vector_bucket_arn():
    """The real GetKnowledgeBase returns indexArn and no vectorBucketArn: the bucket is the part before /index/."""
    ll = V.Llamadas(clientes=_clientes_kb({"indexArn": f"{VB_ARN}/index/legado-kb"}))
    e = V.recolectar(ll, CUENTA, DESDE)
    kb = next(c for c in e["cifrado"] if c["tipo"] == "AWS::Bedrock::KnowledgeBase")
    assert kb["via"] == VB_ARN
    assert kb["llave"] == LLAVE


@pytest.mark.parametrize("config", [{}, {"indexArn": VB_ARN}, {"indexArn": f"{VB_ARN}/index/"}],
                         ids=["sin_arn", "sin_indice", "indice_sin_nombre"])
def test_la_kb_sin_vector_bucket_arn_ni_indice_valido_no_se_resuelve_por_adivinanza(config):
    ll = V.Llamadas(clientes=_clientes_kb(config))
    e = V.recolectar(ll, CUENTA, DESDE)
    kb = next(c for c in e["cifrado"] if c["tipo"] == "AWS::Bedrock::KnowledgeBase")
    assert kb["via"] is None
    assert kb["llave"] == "vector bucket not read"
    assert V.check_cifrado(e)["veredicto"] == "hallazgo"


def test_recolectar_con_el_sello_del_flujo_atrasado_igual_cuenta_la_entrega_y_pasa_h7():
    """The probe's events were delivered, but CloudWatch has not yet moved the stream's lastEventTimestamp past the
    probe (it is eventually consistent): H7 must still see the delivery, never report "no log events delivered"."""
    desde_ms = int(DESDE.timestamp() * 1000)
    clientes = _clientes()
    clientes["logs"] = _Falso({**clientes["logs"]._r,
                               "describe_log_streams": {"logStreams": [
                                   {"logStreamName": "flujo-1", "lastEventTimestamp": desde_ms - 3_600_000},
                                   {"logStreamName": "flujo-2"}]},
                               "get_log_events": {"events": [{"timestamp": desde_ms + 1_500, "message": "m"}]}})
    ll = V.Llamadas(clientes=clientes)
    e = V.recolectar(ll, CUENTA, DESDE, entrega_desde=DESDE)
    r = V.informe(e, ll, identidad="semana19-lectura", desde=DESDE)
    assert r["veredictos"]["entrega_logs"] == "ok"
    assert r["checks"]["entrega_logs"]["eventos"] == 2 and r["checks"]["entrega_logs"]["malos"] == []


def test_recolectar_con_entrega_desde_guarda_la_evidencia_y_pasa_h7():
    desde_ms = int(DESDE.timestamp() * 1000)
    ll = V.Llamadas(clientes=_clientes())
    e = V.recolectar(ll, CUENTA, DESDE, entrega_desde=DESDE)
    assert e["entrega_logs"] == {"grupo": "/semana19/computo/aprobacion", "desde_ms": desde_ms, "eventos": 1,
                                 "flujos": [{"nombre": "flujo-1", "eventos": 1, "primero_ms": desde_ms + 1_500,
                                             "ultimo_ms": desde_ms + 1_500}]}
    r = V.check_entrega_logs(e)
    assert r["veredicto"] == "ok" and r["evidencia"]["flujos"][0]["eventos"] == 1
