"""Week 20, activity 6 (H10, H14): every encryptable resource of every stack is on the project key, computo included, or
is a documented exception with its link. Synthesis only ($0, no AWS calls). Needs aws-cdk-lib (spike-iac job).

The week 19 test (`test_cada_recurso_cifrable_apunta_a_la_llave_del_proyecto`) synthesized control, base and datos
only, so it never saw computo (H10). This one synthesizes every stack with COMPUTO=1, in lab and in prod.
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

S19 = Path(__file__).absolute().parents[1]
APP = S19 / "infra" / "cdk" / "app.py"
sys.path.insert(0, str(S19 / "infra" / "cdk"))

from excepciones import CIFRADO_FUERA_DE_LA_LLAVE  # noqa: E402

PERFILES = ["lab", "prod"]
BASE = "semana19-base"

# Where each encryptable type names its key.
CIFRABLES = {
    "AWS::Logs::LogGroup": ("KmsKeyId",),
    "AWS::S3::Bucket": ("BucketEncryption",),
    "AWS::RDS::DBInstance": ("KmsKeyId",),
    "AWS::DynamoDB::Table": ("SSESpecification", "KMSMasterKeyId"),
    "AWS::SecretsManager::Secret": ("KmsKeyId",),
    "AWS::StepFunctions::StateMachine": ("EncryptionConfiguration", "KmsKeyId"),
    "AWS::S3Vectors::VectorBucket": ("EncryptionConfiguration", "KmsKeyArn"),
    "AWS::Bedrock::DataSource": ("ServerSideEncryptionConfiguration", "KmsKeyArn"),
}


@lru_cache(maxsize=None)
def plantillas(perfil: str) -> dict[str, dict]:
    salida = Path(tempfile.mkdtemp(prefix=f"s19-cifrado-{perfil}-"))
    entorno = {k: v for k, v in os.environ.items() if k != "S19_FORZAR_FALLO"}
    entorno.update({"PERFIL": perfil, "CDK_OUTDIR": str(salida), "COMPUTO": "1"})
    r = subprocess.run([sys.executable, str(APP)], env=entorno, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    return {p.name.removesuffix(".template.json"): json.loads(p.read_text(encoding="utf-8"))
            for p in salida.glob("*.template.json")}


def _valor(propiedades: dict, ruta: tuple[str, ...]):
    for clave in ruta:
        if not isinstance(propiedades, dict) or clave not in propiedades:
            return None
        propiedades = propiedades[clave]
    return propiedades


def llave_de_base(perfil: str) -> str:
    """The logical id of the project key: the only KMS key of the base stack."""
    (llave,) = [k for k, r in plantillas(perfil)[BASE]["Resources"].items() if r["Type"] == "AWS::KMS::Key"]
    return llave


def _en_la_llave(valor, llave: str) -> bool:
    """True when the value references exactly the project key: Ref or Fn::GetAtt on its logical id in base, or the
    import of base's export of that key. A plain string or any other key does not count."""
    if isinstance(valor, list):
        return any(_en_la_llave(v, llave) for v in valor)
    if not isinstance(valor, dict):
        return False
    if valor.get("Ref") == llave or (valor.get("Fn::GetAtt") or [None])[0] == llave:
        return True
    importado = valor.get("Fn::ImportValue")
    if isinstance(importado, str) and importado.startswith(f"{BASE}:ExportsOutputFnGetAtt{llave}"):
        return True
    return any(_en_la_llave(v, llave) for v in valor.values())


def _exceptuado(pila: str, logico: str) -> bool:
    return any(pila == p and logico.startswith(prefijo) for (p, prefijo) in CIFRADO_FUERA_DE_LA_LLAVE)


def fuera_de_la_llave(perfil: str) -> list[tuple[str, str, str]]:
    """(stack, logical id, type) of every encryptable resource not on the project key."""
    fuera, llave = [], llave_de_base(perfil)
    for pila, pl in plantillas(perfil).items():
        for logico, r in pl.get("Resources", {}).items():
            tipo, props = r["Type"], r.get("Properties", {})
            if tipo in CIFRABLES and not _en_la_llave(_valor(props, CIFRABLES[tipo]), llave):
                fuera.append((pila, logico, tipo))
            if tipo == "AWS::Lambda::Function" and props.get("Environment") and not _en_la_llave(props.get("KmsKeyArn"), llave):
                fuera.append((pila, logico, tipo + " (environment)"))
    return fuera


@pytest.mark.parametrize("perfil", PERFILES)
def test_cada_recurso_cifrable_de_todas_las_pilas_esta_en_la_llave_o_es_una_excepcion_documentada(perfil):
    sin_excepcion = [f for f in fuera_de_la_llave(perfil) if not _exceptuado(f[0], f[1])]
    assert sin_excepcion == []


@pytest.mark.parametrize("perfil", PERFILES)
def test_la_prueba_ve_computo_y_cada_tipo_cifrable(perfil):
    """Not vacuous: H10 was a test that never synthesized computo."""
    pl = plantillas(perfil)
    assert "semana19-computo" in pl
    tipos = {r["Type"] for p in pl.values() for r in p.get("Resources", {}).values()}
    assert set(CIFRABLES) <= tipos


def test_cada_excepcion_tiene_razon_y_link_y_existe_en_la_sintesis():
    vistas = {(p, l) for p, l, _ in fuera_de_la_llave("lab")}
    for (pila, prefijo), razon in CIFRADO_FUERA_DE_LA_LLAVE.items():
        assert "https://docs.aws.amazon.com/" in razon, (pila, prefijo)
        assert any(p == pila and l.startswith(prefijo) for p, l in vistas), f"stale exception: {pila}/{prefijo}"


@pytest.mark.parametrize("perfil", PERFILES)
def test_cada_funcion_escribe_en_un_grupo_de_logs_de_la_plantilla(perfil):
    """A function without its log group in CloudFormation gets one from the Lambda runtime, without the key (H10: the
    loader)."""
    sin_grupo = []
    for pila, pl in plantillas(perfil).items():
        for logico, r in pl.get("Resources", {}).items():
            if r["Type"] == "AWS::Lambda::Function" and not _valor(r.get("Properties", {}), ("LoggingConfig", "LogGroup")):
                if not _exceptuado(pila, logico):
                    sin_grupo.append((pila, logico))
    assert sin_grupo == []


@pytest.mark.parametrize("perfil", PERFILES)
def test_la_politica_de_la_llave_no_tiene_principal_comodin_y_s3_vectors_va_condicionado(perfil):
    (llave,) = [r for r in plantillas(perfil)["semana19-base"]["Resources"].values() if r["Type"] == "AWS::KMS::Key"]
    declaraciones = llave["Properties"]["KeyPolicy"]["Statement"]
    for d in declaraciones:
        assert d["Principal"] != "*" and d["Principal"].get("AWS") != "*", d.get("Sid")
    (vectores,) = [d for d in declaraciones if d["Principal"].get("Service") == "indexing.s3vectors.amazonaws.com"]
    assert vectores["Action"] == "kms:Decrypt"
    assert set(vectores["Condition"]) == {"ArnLike", "StringEquals", "ForAnyValue:StringEquals"}
    assert "aws:SourceAccount" in vectores["Condition"]["StringEquals"]


@pytest.mark.parametrize("perfil", PERFILES)
def test_h7_la_entrega_de_logs_descifra_solo_para_esta_cuenta(perfil):
    """Week 21, activity 7 (H7, T8.4): delivery.logs.amazonaws.com acts for any account unless the statement names
    this one (confused deputy). The source is the account's own log delivery."""
    (llave,) = [r for r in plantillas(perfil)["semana19-base"]["Resources"].values() if r["Type"] == "AWS::KMS::Key"]
    (entrega,) = [d for d in llave["Properties"]["KeyPolicy"]["Statement"] if d.get("Sid") == "DeliveryDeLogsDescifra"]
    assert entrega["Action"] == "kms:Decrypt"
    assert entrega["Condition"]["StringEquals"] == {"aws:SourceAccount": {"Ref": "AWS::AccountId"}}
    assert entrega["Principal"] == {"Service": "delivery.logs.amazonaws.com"}
    assert entrega["Condition"]["ArnLike"] == {"aws:SourceArn": {"Fn::Join": ["", [
        "arn:", {"Ref": "AWS::Partition"}, ":logs:us-east-1:", {"Ref": "AWS::AccountId"}, ":*"]]}}
    entregas = [d for d in llave["Properties"]["KeyPolicy"]["Statement"]
                if d.get("Principal") == {"Service": "delivery.logs.amazonaws.com"}]
    assert entregas == [entrega], "no other log-delivery statement may bypass the account and source conditions"


def test_h7_el_retiro_quita_solo_el_permiso_amplio_generado(monkeypatch):
    from types import SimpleNamespace
    import app as APP

    scoped = {"Sid": "DeliveryDeLogsDescifra", "Effect": "Allow", "Action": "kms:Decrypt",
              "Principal": {"Service": "delivery.logs.amazonaws.com"}, "Resource": "*",
              "Condition": {"StringEquals": {"aws:SourceAccount": "111122223333"}}}
    amplio = {"Effect": "Allow", "Action": "kms:Decrypt*",
              "Principal": {"Service": "delivery.logs.amazonaws.com"}, "Resource": "*"}

    class _Cfn:
        def __init__(self):
            self.key_policy = {"Version": "2012-10-17", "Statement": [scoped, amplio]}

    cfn = _Cfn()
    llave = SimpleNamespace(node=SimpleNamespace(default_child=cfn))
    monkeypatch.setattr(APP, "Stack", SimpleNamespace(of=lambda _: SimpleNamespace(resolve=lambda doc: doc)))
    APP.retirar_permiso_amplio_de_entrega_de_logs(llave)
    assert cfn.key_policy == {"Version": "2012-10-17", "Statement": [scoped]}


def test_h7_el_retiro_falla_cerrado_si_cdk_cambia_la_declaracion(monkeypatch):
    from types import SimpleNamespace
    import app as APP

    class _Cfn:
        key_policy = {"Version": "2012-10-17", "Statement": []}

    llave = SimpleNamespace(node=SimpleNamespace(default_child=_Cfn()))
    monkeypatch.setattr(APP, "Stack", SimpleNamespace(of=lambda _: SimpleNamespace(resolve=lambda doc: doc)))
    with pytest.raises(RuntimeError, match="not found exactly once"):
        APP.retirar_permiso_amplio_de_entrega_de_logs(llave)


@pytest.mark.parametrize("perfil", PERFILES)
def test_h12_ninguna_lambda_en_la_vpc_respalda_un_custom_resource(perfil):
    """Week 21, activity 7 (H12): a custom resource answers CloudFormation through a presigned URL on an AWS-owned
    bucket. The S3 gateway endpoint now admits only this account's buckets, so a VPC function behind a custom
    resource would hang the deploy. Every stack, computo included."""
    vistos = 0
    for pila, plantilla in plantillas(perfil).items():
        recursos = plantilla["Resources"]
        for lid, r in recursos.items():
            if r["Type"] == "AWS::CloudFormation::CustomResource" or r["Type"].startswith("Custom::"):
                token = r["Properties"]["ServiceToken"]
                assert set(token) == {"Fn::GetAtt"} and token["Fn::GetAtt"][1] == "Arn", (pila, lid, token)
                funcion = recursos[token["Fn::GetAtt"][0]]
                assert funcion["Type"] == "AWS::Lambda::Function", (pila, lid)
                assert "VpcConfig" not in funcion["Properties"], (pila, lid)
                vistos += 1
    assert vistos >= 2   # the guardrail creator and CDK's default security group cleaner, at least


def test_la_maquina_de_aprobacion_descifra_solo_con_su_contexto_y_sin_via_service():
    """Step Functions: the execution role needs Decrypt and GenerateDataKey with the state machine's ARN as context, and
    kms:ViaService on an execution role can stop executions (step-functions/latest/dg/encryption-at-rest.html)."""
    pl = plantillas("lab")["semana19-computo"]["Resources"]
    (maquina,) = [r for r in pl.values() if r["Type"] == "AWS::StepFunctions::StateMachine"]
    rol = maquina["Properties"]["RoleArn"]["Fn::GetAtt"][0]
    kms = [d for p in pl.values() if p["Type"] == "AWS::IAM::Policy" and {"Ref": rol} in p["Properties"]["Roles"]
           for d in p["Properties"]["PolicyDocument"]["Statement"] if "kms:" in json.dumps(d["Action"])]
    assert kms, "the state machine's role has no KMS permission"
    # Every KMS statement is bound to an encryption context: the state machine's own ARN, or CloudWatch Logs (ArnLike,
    # so the logs ARN pattern is a pattern; ValidatePolicy WILDCARD_WITHOUT_LIKE_OPERATOR on StringEquals). Week 19's
    # unconditioned grant (#227) is gone: with KmsDirectoDelLimite the boundary no longer narrows it.
    contextos = {}
    for d in kms:
        assert "kms:ViaService" not in json.dumps(d.get("Condition", {}))
        ((operador, claves),) = d["Condition"].items()
        ((clave, _),) = claves.items()
        contextos[clave] = (operador, sorted(d["Action"] if isinstance(d["Action"], list) else [d["Action"]]))
    assert contextos == {
        "kms:EncryptionContext:aws:states:stateMachineArn": ("StringEquals", ["kms:Decrypt", "kms:GenerateDataKey"]),
        "kms:EncryptionContext:SourceArn": ("ArnLike", ["kms:GenerateDataKey"])}


def test_h14_el_bootstrap_crea_su_propia_llave_para_los_assets():
    """H14: without --bootstrap-customer-key the CDK CLI passes AWS_MANAGED_KEY and the assets bucket (templates and
    Lambda code) is on aws/s3. With it, the bootstrap template creates alias/cdk-s19-assets-key and the bucket uses it
    (bootstrap template, CDK 2.1149.0). Its own key, because the bootstrap is created before base and outlives it."""
    script = (S19 / "infra" / "desplegar.sh").read_text(encoding="utf-8")
    comando = script[script.index("cdk bootstrap "):].split("2>&1", 1)[0]
    assert "--bootstrap-customer-key" in comando
    assert "--bootstrap-kms-key-id" not in comando


@pytest.mark.parametrize("valor, esperado", [
    ({"Fn::GetAtt": ["Llave0AEC6D4F", "Arn"]}, True),
    ({"Fn::ImportValue": "semana19-base:ExportsOutputFnGetAttLlave0AEC6D4FArn4D8B99D4"}, True),
    ({"Fn::GetAtt": ["LlaveAlertasE57DA12B", "Arn"]}, False),          # another key whose id starts with Llave
    ({"Fn::GetAtt": ["LlaveOtra1234", "Arn"]}, False),
    ("arn:aws:kms:us-east-1:111111111111:alias/aws/logs-Llave0AEC6D4F", False),   # the id inside a plain string
    (None, False)])
def test_solo_cuenta_la_llave_del_proyecto_no_cualquier_llave_que_empiece_con_llave(valor, esperado):
    """Week 20, activity 9: the check matched the substring "Llave", so the control stack's alerts key passed as the
    project key. It now requires a reference to the base key's logical id, or the export of exactly that key."""
    assert _en_la_llave(valor, llave_de_base("lab")) is esperado


@pytest.mark.parametrize("perfil", PERFILES)
def test_la_llave_de_alertas_solo_cifra_su_tema_y_el_grupo_del_pronostico(perfil):
    """ADR 0020 §4 and week 20, activity 9: control is deployed before base, so two of its resources use its own
    alerts key. Only those two."""
    control = plantillas(perfil)["semana19-control"]["Resources"]
    (llave,) = [k for k, r in control.items() if r["Type"] == "AWS::KMS::Key"]
    en_alertas = {k for k, r in control.items()
                  if json.dumps(r.get("Properties", {})).count(f'"Fn::GetAtt": ["{llave}", "Arn"]')
                  and r["Type"] in ("AWS::Logs::LogGroup", "AWS::SNS::Topic")}
    assert {k.rstrip("0123456789ABCDEF") for k in en_alertas} == {"LogsPronostico", "TemaAlertas"}
