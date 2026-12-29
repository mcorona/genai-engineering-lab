"""Week 19, activity 3: foundation stack (CDK, Python). Synthesis only; $0, no AWS calls.

Two stacks per profile (PERFIL=lab|prod, default lab; the profile values are in ../../spike/perfiles.json):

- semana19-control (persistent, $0/h). Permission boundary, freeze policy (attached by the budget action), the
  execution policy for the CDK bootstrap, the deploy role, the budget with its action, and Cost Anomaly Detection.
  It has no assets, so it is deployed with `aws cloudformation deploy` before the bootstrap exists.
- semana19-base (ephemeral). KMS key, VPC (private isolated subnets, no internet gateway, no NAT), S3 gateway
  endpoint, interface endpoints of ADR 0005 in one AZ in lab (ADR 0006), security groups and VPC flow logs.

Every role created by these stacks gets the permission boundary semana19-limite (Aspect). Every log group gets a
retention (Aspect). cdk-nag AwsSolutions runs last; each suppression carries its reason.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import aws_cdk as cdk
import jsii
from aws_cdk import Aspects, Aws, CfnParameter, Duration, IAspect, RemovalPolicy, Stack, Tags
from aws_cdk import aws_bedrock as bedrock
from aws_cdk import aws_bedrockagentcore as agentcore
from aws_cdk import aws_budgets as budgets
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_apigatewayv2 as apigwv2
from aws_cdk import aws_apigatewayv2_authorizers as apigwv2_auth
from aws_cdk import aws_apigatewayv2_integrations as apigwv2_int
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_stepfunctions as sfn
from aws_cdk import aws_stepfunctions_tasks as tasks
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from aws_cdk import aws_rds as rds
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3vectors as s3v
from aws_cdk import aws_sns as sns
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_lambda_destinations as destinos
from aws_cdk import aws_logs as logs
from cdk_nag import AwsSolutionsChecks, NagPackSuppression, NagSuppressions
from constructs import Construct

from excepciones import EXCEPCIONES
import tablero as T  # week 20, activity 8 (ADR 0020); it also puts semana-19 on sys.path
from agente import perillas  # noqa: E402  (no imports of its own: the CDK-only CI job loads it)
from comun.cargar import cargar  # noqa: E402  (standard library only, like perillas)

PERFILES = json.loads((Path(__file__).resolve().parents[2] / "spike" / "perfiles.json").read_text(encoding="utf-8"))
PERFIL = os.environ.get("PERFIL", "lab")
CFG = PERFILES[PERFIL]
# Week 20, activity 6 (ADR 0017, ADR 0018): throttling per route, reserved concurrency and the agent's deadlines,
# derived by semana-20/capacidad/limites.py (a test rebuilds them from the quota and the measured steps).
CAP = CFG["capacidad"]
BORRADO = RemovalPolicy.RETAIN if CFG["politica_borrado"] == "RETAIN" else RemovalPolicy.DESTROY
REGION = "us-east-1"

# Names fixed in the repo. They are not secrets and they contain no account ID.
LIMITE = "semana19-limite"
ID_LIMITE = "Limite"  # construct id of the boundary policy in semana19-control; AplicarLimite looks it up by this id
CONGELAR = "semana19-congelar"
EJECUCION_CFN = "semana19-cfn-exec"
EJECUCION_CFN_IA = "semana19-cfn-exec-ia"  # split from semana19-cfn-exec: over the 6,144-character managed policy limit
EJECUCION_CFN_COMPUTO = "semana19-cfn-exec-computo"  # stack semana19-computo: approval workflow, Cognito and HTTP API
EJECUCION_CFN_DATOS = "semana19-cfn-exec-datos"
EJECUCION_CFN_AGENTES = "semana19-cfn-exec-agentes"  # activity 7: stacks semana19-gateway and semana19-agentes-comparacion
DESPLIEGUE = "semana19-despliegue"
ROL_PRESUPUESTO = "semana19-accion-presupuesto"
OPERADOR = "manuel-admin"
PRESUPUESTO = "semana19"
# Monthly (AWS Budgets has no weekly period). Manuel's cap is USD 10 per week (2026-11-18); a monthly USD 10 would
# freeze deploys around the 24th at the base's burn, so the monthly limit is USD 50 (his choice, 2026-11-18; above
# 10 x 30/7 = 42.86). No AWS setting alerts on one week over USD 10: that is checked by hand. It was 10.0, then 5.0.
PRESUPUESTO_USD = 50.0
PREFIJO_ROLES_CDK = "cdk-s19-"
ETIQUETA_COSTO = "user:proyecto$semana19"
GRUPO_FLOW_LOGS = "/semana19/base/flowlogs"
PREFIJO_LOGS = "/semana19/"
# Roles that call KMS without kms:ViaService (permissions boundary, KmsDirectoDelLimite). Week 20, activity 6 (H10).
ROL_MAQUINA_APROBACION = "semana19-aprobacion-sfn"
ROL_KB = "semana19-kb"
ROLES_KMS_DIRECTO = ("semana19-gateway-*", ROL_KB, ROL_MAQUINA_APROBACION)

ARN_PARTICION = f"arn:{Aws.PARTITION}"




def arn_iam(recurso: str) -> str:
    return f"{ARN_PARTICION}:iam::{Aws.ACCOUNT_ID}:{recurso}"


ARN_LIMITE = arn_iam(f"policy/{LIMITE}")
ARN_CONGELAR = arn_iam(f"policy/{CONGELAR}")
ARN_EJECUCION_CFN = arn_iam(f"policy/{EJECUCION_CFN}")
ARN_EJECUCION_CFN_IA = arn_iam(f"policy/{EJECUCION_CFN_IA}")
ARN_EJECUCION_CFN_COMPUTO = arn_iam(f"policy/{EJECUCION_CFN_COMPUTO}")
ARN_EJECUCION_CFN_DATOS = arn_iam(f"policy/{EJECUCION_CFN_DATOS}")
ARN_EJECUCION_CFN_AGENTES = arn_iam(f"policy/{EJECUCION_CFN_AGENTES}")
ARN_DESPLIEGUE = arn_iam(f"role/{DESPLIEGUE}")

# Create and update actions that the freeze denies on the deploy role, the CDK deploy role and the CDK execution
# role. Delete actions are not here: destroying must keep working while the budget action is on.
CREAR_Y_ACTUALIZAR = [
    "cloudformation:CreateStack", "cloudformation:UpdateStack", "cloudformation:CreateChangeSet",
    "cloudformation:ExecuteChangeSet",
    "ec2:Create*", "ec2:Modify*", "ec2:Associate*", "ec2:Attach*", "ec2:Authorize*",
    "iam:Create*", "iam:Put*", "iam:Attach*", "iam:Update*",
    "kms:Create*", "kms:Put*", "kms:Enable*", "kms:TagResource",
    "logs:Create*", "logs:Put*",
    "s3:CreateBucket", "s3:PutObject", "s3:PutBucket*",
    "lambda:Create*", "lambda:Update*",
    "states:Create*", "states:Update*",
    "ecr:Create*", "ecr:Put*",
    "ssm:PutParameter",
    "budgets:Create*", "budgets:Update*", "ce:Create*", "ce:Update*",
    "rds:Create*", "rds:Modify*",
    "bedrock:Create*", "bedrock:Update*",
    "bedrock-agentcore:Create*", "bedrock-agentcore:Update*",
]


def _declaracion(**kwargs) -> iam.PolicyStatement:
    return iam.PolicyStatement(**kwargs)


def politica_limite() -> list[iam.PolicyStatement]:
    """Maximum permissions of any role the stacks create. Roles get only what they need inside this."""
    # Activity 7: the managed policy limit is 6,144 characters and this one was at 5,975. The statements with the same
    # actions (log writes) or with resource '*' and no condition are merged: the same permissions in fewer statements.
    return [
        # Log writes: the project's groups (/semana19/*, the guardrail creator's /semana19/ia/* among them). Week 20,
        # activity 6 (H10): the loader writes to /semana19/datos/cargador, so /aws/lambda/semana19-datos* is gone.
        # Week 20, activity 4: /semana19/ia/*:* is gone, for room;
        # /semana19/* already covers it ("If the * wildcard is the last character of a resource ARN segment, it can
        # expand to match beyond the colon boundaries", IAM Resource element, read 2026-11-27), as it covers the
        # agent's span streams in /semana19/agente/spans.
        _declaracion(sid="LogsDelLimite", actions=["logs:CreateLogStream", "logs:PutLogEvents"],
                     resources=[f"arn:{Aws.PARTITION}:logs:{REGION}:{Aws.ACCOUNT_ID}:log-group:{PREFIJO_LOGS}*"]),
        # Actions AWS does not authorize on a narrower resource (one statement; the reasons per group are in EXCEPCIONES):
        # describing log groups; log delivery, which Step Functions validates with the machine's role (activity 6);
        # X-Ray traces; reading CloudFormation; the default security group's rules (CDK's custom resource empties them);
        # the network interfaces of a Lambda in the VPC; and the answer to a task token (no resource type).
        _declaracion(sid="SinArnDelLimite", actions=[
            "logs:DescribeLogGroups", "logs:DescribeLogStreams",
            "logs:CreateLogDelivery", "logs:GetLogDelivery", "logs:UpdateLogDelivery", "logs:DeleteLogDelivery",
            "logs:ListLogDeliveries", "logs:PutResourcePolicy", "logs:DescribeResourcePolicies",
            "xray:PutTraceSegments", "xray:PutTelemetryRecords", "xray:GetSamplingRules", "xray:GetSamplingTargets",
            *(["xray:PutSpans"] if trazas_activas() else []),
            "cloudformation:Describe*", "cloudformation:Get*", "cloudformation:List*",
            "ec2:DescribeSecurityGroups", "ec2:RevokeSecurityGroupIngress", "ec2:RevokeSecurityGroupEgress",
            "ec2:CreateNetworkInterface", "ec2:DescribeNetworkInterfaces", "ec2:DeleteNetworkInterface",
            "ec2:AssignPrivateIpAddresses", "ec2:UnassignPrivateIpAddresses",
            "states:SendTaskSuccess", "states:SendTaskFailure"], resources=["*"]),
        # KMS only through DynamoDB (the project's tables, activity 6), S3 and Secrets Manager (the datos stack and the
        # judge's bucket) in this Region. Activity 8 merged the two statements with these same actions, to make room:
        # key/* and '*' are the same resources for these KMS actions, so the permissions do not change.
        _declaracion(sid="KmsViaServiciosDelLimite", actions=[
            "kms:Decrypt", "kms:Encrypt", "kms:GenerateDataKey*", "kms:DescribeKey"],
            resources=[f"arn:{Aws.PARTITION}:kms:{REGION}:{Aws.ACCOUNT_ID}:key/*"],
            conditions={"StringEquals": {"kms:ViaService": [f"{s}.{REGION}.amazonaws.com"
                                                            for s in ("dynamodb", "s3", "secretsmanager")]}}),
        # Invoking the project's functions (the questions function starts the agent asynchronously, activity 6).
        _declaracion(sid="InvocarFuncionesDelLimite", actions=["lambda:InvokeFunction"],
                     resources=[f"arn:{Aws.PARTITION}:lambda:{REGION}:{Aws.ACCOUNT_ID}:function:semana19-*"]),
        # DynamoDB for the project's tables only (the tables' own roles get their exact table in their identity policy).
        _declaracion(sid="DynamoDBDelLimite", actions=[
            "dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:DeleteItem"],
            resources=[f"arn:{Aws.PARTITION}:dynamodb:{REGION}:{Aws.ACCOUNT_ID}:table/semana19-*"]),
        _declaracion(sid="CdkAssumeRoles", actions=["sts:AssumeRole"],
                     resources=[arn_iam(f"role/{PREFIJO_ROLES_CDK}*")]),
        # Key use only when the call comes through Bedrock or AgentCore in this Region (kms:ViaService): the guardrail
        # creator and the comparison agent (bedrock), the gateway encrypted with the base key (activity 7, bedrock-agentcore).
        _declaracion(sid="KmsParaBedrockDelLimite", actions=[
            "kms:Decrypt", "kms:Encrypt", "kms:GenerateDataKey*", "kms:DescribeKey", "kms:CreateGrant"],
            resources=[f"arn:{Aws.PARTITION}:kms:{REGION}:{Aws.ACCOUNT_ID}:key/*"],
            conditions={"StringEquals": {"kms:ViaService": [f"bedrock.{REGION}.amazonaws.com",
                                                            f"bedrock-agentcore.{REGION}.amazonaws.com"]}}),
        # Roles that call KMS themselves (no kms:ViaService), each named here; their own policy names the base key.
        # The gateway's roles encrypt the target's configuration (activity 7). Week 20, activity 6 (H10): the state
        # machine's role encrypts executions, and kms:ViaService on it can stop them (step-functions/latest/dg/
        # encryption-at-rest.html); the Knowledge Base's role encrypts the ingestion's transient data
        # (bedrock/latest/userguide/encryption-kb.html).
        _declaracion(sid="KmsDirectoDelLimite", actions=[
            "kms:Decrypt", "kms:GenerateDataKey", "kms:DescribeKey", "kms:CreateGrant"],
            resources=[f"arn:{Aws.PARTITION}:kms:{REGION}:{Aws.ACCOUNT_ID}:key/*"],
            conditions={"ArnLike": {"aws:PrincipalArn": [arn_iam(f"role/{r}") for r in ROLES_KMS_DIRECTO]}}),
        # Ceiling for the guardrail creator's role (stack semana19-ia): Guardrail actions only, in this account and Region.
        _declaracion(sid="GuardrailDelLimite", actions=[
            "bedrock:CreateGuardrail", "bedrock:UpdateGuardrail", "bedrock:DeleteGuardrail", "bedrock:GetGuardrail",
            "bedrock:CreateGuardrailVersion", "bedrock:TagResource"],
            resources=[f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:guardrail/*",
                       f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:guardrail-profile/us.guardrail.v1:0"]),
        _declaracion(sid="AdjuntarPoliticasAlRolDeDespliegue", actions=["iam:AttachRolePolicy", "iam:DetachRolePolicy"],
                     resources=[ARN_DESPLIEGUE]),
        # Ceiling of the data roles: what the KB (semana19-kb) and the loader need. Each statement
        # is scoped by prefix or by service; the role's own policy decides the rest.
        # Read and list in one statement (activity 8): GetObject applies only to objects and ListBucket only to the bucket,
        # so the permissions are the same as the two statements before. One ARN covers the buckets and their objects:
        # "The asterisk (*) character can expand to replace everything within a segment, including characters like a
        # forward slash (/)" (IAM Resource element, read 2026-11-27); week 20, activity 4 dropped the /* twin for room.
        _declaracion(sid="DocsDatosLeerYListar", actions=["s3:GetObject", "s3:ListBucket"],
                     resources=[f"arn:{Aws.PARTITION}:s3:::semana19-datos*"]),
        _declaracion(sid="DocsDatosEscribir", actions=["s3:PutObject"],
                     resources=[f"arn:{Aws.PARTITION}:s3:::semana19-datos*/docs/*"]),
        _declaracion(sid="IndiceKbDatos", actions=["s3vectors:GetIndex", "s3vectors:PutVectors", "s3vectors:GetVectors",
                                                   "s3vectors:DeleteVectors", "s3vectors:QueryVectors",
                                                   "s3vectors:ListVectors"],
                     resources=[f"arn:{Aws.PARTITION}:s3vectors:{REGION}:{Aws.ACCOUNT_ID}:bucket/semana19-kb-*/index/*"]),
        _declaracion(sid="EmbeberConTitan", actions=["bedrock:InvokeModel"],
                     resources=[f"arn:{Aws.PARTITION}:bedrock:{REGION}::foundation-model/amazon.titan-embed-text-v2:0"]),
        _declaracion(sid="SecretoBdLeer", actions=["secretsmanager:GetSecretValue"],
                     resources=[f"arn:{Aws.PARTITION}:secretsmanager:{REGION}:{Aws.ACCOUNT_ID}:secret:semana19datos*"]),
        # Ceiling of the computo roles (activity 6): what the agent, the tools, the writer and the approval flow call.
        # Without these the boundary denies the call even though the role's own policy allows it (verified with
        # iam simulate-principal-policy on the deployed roles: implicitDeny, AllowedByPermissionsBoundary=False).
        # The comparison agent (Bedrock Agents, activity 7) also streams and reads the profile and the model
        # (bedrock/latest/userguide/agents-permissions.html, inference profiles).
        _declaracion(sid="ModeloDelAgenteDelLimite", actions=[
            "bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream", "bedrock:GetInferenceProfile",
            "bedrock:GetFoundationModel"], resources=[*arns_en_el_limite(modelo_agente()), ARN_PERFILES_DE_APLICACION,
                                                      *[f"arn:{Aws.PARTITION}:bedrock:*::foundation-model/{m.split('.', 1)[1]}"
                                                        for m in candidatos_del_ruteo() if m != modelo_agente()]]),
        # Week 20, activity 4: with RUTEO=r1, the router candidates' foundation models; their application profiles are
        # under application-inference-profile/* already (r1 requires the profiles, so no system profile is added).
        # The profile in any Region (activity 8, for room): a ceiling over the three destinations the role names.
        # Week 20, activity 6 (H2): Retrieve joins ApplyGuardrail on the account's Bedrock resources in this Region. Each
        # action applies only to its own resource type (guardrail, knowledge-base), so the ceiling stays the same for
        # ApplyGuardrail; one statement for both keeps the boundary under IAM's 6,144 characters with RUTEO=r1.
        _declaracion(sid="BedrockDelAgenteDelLimite", actions=["bedrock:ApplyGuardrail", "bedrock:Retrieve"],
                     resources=[f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:*",
                                f"arn:{Aws.PARTITION}:bedrock:*:{Aws.ACCOUNT_ID}:guardrail-profile/us.guardrail.v1:0"]),
        _declaracion(sid="ConectarBdDelLimite", actions=["rds-db:connect"],
                     resources=[f"arn:{Aws.PARTITION}:rds-db:{REGION}:{Aws.ACCOUNT_ID}:dbuser:*/{u}"
                                for u in USUARIOS_BD_COMPUTO]),
        _declaracion(sid="ArrancarAprobacionDelLimite", actions=["states:StartExecution"],
                     resources=[f"arn:{Aws.PARTITION}:states:{REGION}:{Aws.ACCOUNT_ID}:stateMachine:semana19-*"]),
        # The gateway's role evaluates the Cedar policies (activity 7): both actions need the engine and the gateway
        # (bedrock-agentcore/latest/devguide/policy-permissions.html).
        _declaracion(sid="PolicyDelGatewayDelLimite", actions=[
            "bedrock-agentcore:AuthorizeAction", "bedrock-agentcore:PartiallyAuthorizeActions",
            "bedrock-agentcore:GetPolicyEngine"],
            resources=[f"arn:{Aws.PARTITION}:bedrock-agentcore:{REGION}:{Aws.ACCOUNT_ID}:policy-engine/semana19*",
                       f"arn:{Aws.PARTITION}:bedrock-agentcore:{REGION}:{Aws.ACCOUNT_ID}:gateway/semana19-*"]),
        # Ceiling of the judge's service role (stack semana19-eval, activity 8): the judge model and the bucket. Actions
        # from bedrock/latest/userguide/judge-service-roles.html; the role's own policy names the exact bucket.
        _declaracion(sid="ModeloDelJuezDelLimite", actions=[
            "bedrock:InvokeModel", "bedrock:CreateModelInvocationJob", "bedrock:StopModelInvocationJob"],
            resources=arns_en_el_limite(modelo_juez())),
        _declaracion(sid="BucketDelJuezDelLimite", actions=ACCIONES_S3_DEL_JUEZ,     # bucket and objects, as above
                     resources=[f"arn:{Aws.PARTITION}:s3:::semana19-eval-*"]),
    ]


# The judge's S3 actions (judge-service-roles.html, statement FetchAndUpdateOutputBucket).
ACCIONES_S3_DEL_JUEZ = ["s3:GetObject", "s3:ListBucket", "s3:PutObject", "s3:GetBucketLocation", "s3:AbortMultipartUpload",
                        "s3:ListBucketMultipartUploads"]


def _semana19_en_ruta() -> None:
    import sys as _sys
    if str(Path(__file__).resolve().parents[2]) not in _sys.path:
        _sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def _config():
    _semana19_en_ruta()
    from ia import config
    return config


def modelo_agente() -> str:
    return _config().MODELO_ID


def modelo_juez() -> str:
    return _config().MODELO_JUEZ_ID


def perfiles_de_aplicacion() -> dict[str, str]:
    """Week 20, activity 2: component -> the system profile its application inference profile copies (ia/config.py)."""
    return dict(_config().PERFILES_DE_APLICACION)


def usar_perfil_de_aplicacion() -> bool:
    return bool(_config().USAR_PERFIL_DE_APLICACION)


def nombre_perfil_de_aplicacion(componente: str) -> str:
    return f"semana19-{componente}"


def sin_endpoints_de_interfaz() -> bool:
    """Week 20, activity 5 (ADR 0016): base without its interface endpoints during a batch job's wait."""
    return os.environ.get("SIN_ENDPOINTS_DE_INTERFAZ") == "1"


def modo_lote() -> bool:
    """Week 20, activity 5 (ADR 0016): LOTE=1 synthesizes semana19-eval without computo, for the batch job."""
    return os.environ.get("LOTE") == "1"


def ruteo() -> str:
    """The router's mode (week 20, activity 4; ADR 0015), chosen at synth time like the cache: RUTEO overrides
    ia/config.py for one deploy. Unknown values stop the synth; so does a 1-hour TTL with a Nova candidate (Nova takes
    only the 5-minute TTL), and r1 without the application profiles (ADR 0015 section 6: one per candidate)."""
    c = _config()
    modo = os.environ.get("RUTEO") or c.RUTEO
    if modo not in c.MODOS_RUTEO:
        raise RuntimeError(f"unknown RUTEO: {modo}")
    ttl = os.environ.get("CACHE_TTL") or c.CACHE_TTL
    if modo == "r1" and ttl != "5m" and any(m.startswith("us.amazon.nova") for m in c.RUTEO_CANDIDATOS):
        raise RuntimeError(f"CACHE_TTL={ttl} with RUTEO=r1: Nova takes only the 5-minute TTL")
    if modo == "r1" and not c.USAR_PERFIL_DE_APLICACION:
        raise RuntimeError("RUTEO=r1 needs USAR_PERFIL_DE_APLICACION: each candidate is called by its application profile")
    return modo


def candidatos_del_ruteo() -> tuple[str, ...]:
    """The router's candidates (ia/config.py, cheapest first) with RUTEO=r1; none with off, so today's templates."""
    return tuple(_config().RUTEO_CANDIDATOS) if ruteo() == "r1" else ()


def perfiles_del_ruteo() -> dict[str, str]:
    """Candidate -> the component name of its application profile, for the candidates without one today (Haiku 4.5
    is the agent's own `agente`)."""
    c = _config()
    return {m: c.PERFIL_POR_CANDIDATO[m] for m in candidatos_del_ruteo()
            if c.PERFIL_POR_CANDIDATO[m] not in c.PERFILES_DE_APLICACION}


def id_logico(nombre: str) -> str:
    """agente-nova-lite -> AgenteNovaLite."""
    return "".join(p.capitalize() for p in nombre.split("-"))


def arn_perfil_de_sistema(perfil: str) -> str:
    return f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:inference-profile/{perfil}"


ARN_PERFILES_DE_APLICACION = f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:application-inference-profile/*"


def arns_en_el_limite(perfil: str) -> list[str]:
    """In the boundary (activity 8, for room under the 6,144-character limit): the profile in this account and its
    foundation model in any Region, the same form as the agent role's own grant (ModeloDeHaikuPorConverse)."""
    return [f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:inference-profile/{perfil}",
            f"arn:{Aws.PARTITION}:bedrock:*::foundation-model/{perfil.split('.', 1)[1]}"]


def arns_modelo_del_juez() -> list[str]:
    """The judge's inference profile in this account and its foundation model in each destination Region (the
    judge role's own grant, stack semana19-eval)."""
    c = _config()
    fundacion = c.MODELO_JUEZ_ID.split(".", 1)[1]
    return [f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:inference-profile/{c.MODELO_JUEZ_ID}",
            *[f"arn:{Aws.PARTITION}:bedrock:{r}::foundation-model/{fundacion}" for r in c.REGIONES_DEL_JUEZ]]


# Destination Regions of the US cross-Region profiles (model and guardrail), as `aws bedrock get-inference-profile`
# lists them for the agent's model and as the guardrail-profile permissions page lists them for us.guardrail.v1:0.
REGIONES_PERFIL_US = ("us-east-1", "us-east-2", "us-west-2")
# The database users the computo functions connect as (IAM auth): the tools read, the writer writes purchase_orders.
USUARIOS_BD_COMPUTO = ("copilot_ro", "order_writer")


def arns_modelo_del_agente() -> list[str]:
    """The agent's inference profile in this account and its foundation model in each destination Region."""
    import sys as _sys
    if str(Path(__file__).resolve().parents[2]) not in _sys.path:
        _sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from ia.config import MODELO_ID  # the one place the model id lives (ia/config.py)
    fundacion = MODELO_ID.split(".", 1)[1]
    return [f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:inference-profile/{MODELO_ID}",
            *[f"arn:{Aws.PARTITION}:bedrock:{r}::foundation-model/{fundacion}" for r in REGIONES_PERFIL_US]]


def arns_perfil_guardrail() -> list[str]:
    """ApplyGuardrail with a cross-Region guardrail is also authorized against the profile in each destination Region."""
    return [f"arn:{Aws.PARTITION}:bedrock:{r}:{Aws.ACCOUNT_ID}:guardrail-profile/us.guardrail.v1:0"
            for r in REGIONES_PERFIL_US]


def politica_congelar() -> list[iam.PolicyStatement]:
    return [_declaracion(sid="NoCrearNiActualizarMientrasEsteActiva", effect=iam.Effect.DENY,
                         actions=CREAR_Y_ACTUALIZAR, resources=["*"])]


def politica_ejecucion_cfn() -> list[iam.PolicyStatement]:
    """Execution policy of the CDK bootstrap (not AdministratorAccess). Roles only with the boundary attached."""
    grupos = f"arn:{Aws.PARTITION}:logs:{REGION}:{Aws.ACCOUNT_ID}:log-group:{PREFIJO_LOGS}*"
    return [
        _declaracion(sid="VpcYRedes", actions=[
            "ec2:CreateVpc", "ec2:DeleteVpc", "ec2:ModifyVpcAttribute", "ec2:CreateSubnet", "ec2:DeleteSubnet",
            "ec2:CreateRouteTable", "ec2:DeleteRouteTable", "ec2:AssociateRouteTable", "ec2:DisassociateRouteTable",
            "ec2:CreateSecurityGroup", "ec2:DeleteSecurityGroup", "ec2:AuthorizeSecurityGroupIngress",
            "ec2:AuthorizeSecurityGroupEgress", "ec2:RevokeSecurityGroupIngress", "ec2:RevokeSecurityGroupEgress",
            "ec2:CreateVpcEndpoint", "ec2:DeleteVpcEndpoints", "ec2:ModifyVpcEndpoint",
            "ec2:CreateFlowLogs", "ec2:DeleteFlowLogs", "ec2:CreateTags", "ec2:DeleteTags", "ec2:Describe*",
            "ec2:CreateInternetGateway", "ec2:DeleteInternetGateway"], resources=["*"]),
        _declaracion(sid="LlavesKms", actions=[
            "kms:CreateKey", "kms:CreateAlias", "kms:DeleteAlias", "kms:EnableKeyRotation", "kms:PutKeyPolicy",
            "kms:ScheduleKeyDeletion", "kms:TagResource", "kms:DescribeKey", "kms:GetKeyPolicy",
            "kms:GetKeyRotationStatus", "kms:ListResourceTags", "kms:CancelKeyDeletion"], resources=["*"]),
        _declaracion(sid="GruposDeLogs", actions=[
            "logs:CreateLogGroup", "logs:DeleteLogGroup", "logs:PutRetentionPolicy", "logs:DeleteRetentionPolicy",
            "logs:AssociateKmsKey", "logs:DisassociateKmsKey", "logs:TagResource", "logs:UntagResource",
            "logs:TagLogGroup"], resources=[grupos]),
        _declaracion(sid="DescribirGruposDeLogs", actions=["logs:DescribeLogGroups"], resources=["*"]),
        _declaracion(sid="LeerRolFlowLogs", actions=["iam:GetRole", "iam:GetRolePolicy", "iam:ListRolePolicies",
                                                     "iam:ListAttachedRolePolicies", "iam:ListRoleTags"],
                     resources=[arn_iam("role/semana19-flow-logs")]),
        _declaracion(sid="BorrarRolFlowLogs", actions=["iam:DeleteRole", "iam:DeleteRolePolicy", "iam:DetachRolePolicy"],
                     resources=[arn_iam("role/semana19-flow-logs")]),
        _declaracion(sid="PasarRolFlowLogsASuServicio", actions=["iam:PassRole"],
                     resources=[arn_iam("role/semana19-flow-logs")],
                     conditions={"StringEquals": {"iam:PassedToService": "vpc-flow-logs.amazonaws.com"}}),
        _declaracion(sid="PasarRolDelCustomResourceDelProyecto", actions=["iam:PassRole"],
                     resources=[arn_iam("role/semana19-base-CustomVpcRestrictDefaultSGCustomResou*")],
                     conditions={"StringEquals": {"iam:PassedToService": "lambda.amazonaws.com"}}),
        _declaracion(sid="PoliticasYAdjuntosDeRolesDelBase", actions=[
            "iam:PutRolePolicy", "iam:DeleteRolePolicy", "iam:GetRolePolicy", "iam:ListRolePolicies",
            "iam:AttachRolePolicy", "iam:DetachRolePolicy", "iam:ListAttachedRolePolicies", "iam:ListRoleTags"],
            resources=[arn_iam("role/semana19-base-*")]),
        _declaracion(sid="BorrarRolesDelBase", actions=["iam:DeleteRole"],
                     resources=[arn_iam("role/semana19-base-*")]),
        # CloudFormation tags a new role with a separate TagRole call, which carries no boundary key, so RolesConLimite
        # does not cover it (activity 9, 2026-11-21: the first base from scratch since 2026-11-14 failed on
        # semana19-flow-logs with UnauthorizedTaggingOperation). Datos, ia and computo list it the same way.
        _declaracion(sid="EtiquetarRolesDelBase", actions=["iam:TagRole", "iam:UntagRole"],
                     resources=[arn_iam("role/semana19-flow-logs"), arn_iam("role/semana19-base-*")]),
        _declaracion(sid="LeerActivosDelBootstrap", actions=["s3:GetObject", "s3:GetObjectVersion", "s3:GetBucketLocation",
                                                             "s3:ListBucket"],
                     resources=[f"arn:{Aws.PARTITION}:s3:::cdk-s19-assets-{Aws.ACCOUNT_ID}-{REGION}",
                                f"arn:{Aws.PARTITION}:s3:::cdk-s19-assets-{Aws.ACCOUNT_ID}-{REGION}/*"]),
        _declaracion(sid="DescifrarActivosConS3", actions=["kms:Decrypt", "kms:DescribeKey"], resources=["*"],
                     conditions={"StringEquals": {"kms:ViaService": f"s3.{REGION}.amazonaws.com"}}),
        _declaracion(sid="VersionDelBootstrap", actions=["ssm:GetParameter", "ssm:GetParameters"],
                     resources=[f"arn:{Aws.PARTITION}:ssm:{REGION}:{Aws.ACCOUNT_ID}:parameter/cdk-bootstrap/s19/version"]),
        _declaracion(sid="FuncionesDeCustomResourceDelProyecto", actions=[
            "lambda:CreateFunction", "lambda:DeleteFunction", "lambda:GetFunction", "lambda:UpdateFunctionCode",
            "lambda:UpdateFunctionConfiguration", "lambda:InvokeFunction", "lambda:AddPermission",
            "lambda:RemovePermission", "lambda:TagResource", "lambda:ListVersionsByFunction",
            "lambda:PublishVersion", "lambda:GetFunctionConfiguration"],
            resources=[f"arn:{Aws.PARTITION}:lambda:{REGION}:{Aws.ACCOUNT_ID}:function:semana19-*"]),
        _declaracion(sid="RolesConLimite", actions=[
            "iam:CreateRole", "iam:DeleteRole", "iam:GetRole", "iam:PassRole", "iam:AttachRolePolicy",
            "iam:DetachRolePolicy", "iam:PutRolePolicy", "iam:DeleteRolePolicy", "iam:GetRolePolicy",
            "iam:ListRolePolicies", "iam:ListAttachedRolePolicies", "iam:TagRole", "iam:UntagRole",
            "iam:UpdateAssumeRolePolicy", "iam:ListRoleTags"],
            resources=[arn_iam(f"role/{PREFIJO_LOGS.strip('/')}*"), arn_iam("role/semana19-*")],
            conditions={"StringEquals": {"iam:PermissionsBoundary": ARN_LIMITE}}),
    ]


def politica_ejecucion_ia() -> list[iam.PolicyStatement]:
    """Second execution policy of the bootstrap, for the stacks semana19-ia (prompts, guardrail creator) and, since
    activity 8, semana19-eval (the judge's bucket and role). Split from semana19-cfn-exec, which exceeded the
    6,144-character managed policy limit."""
    return [
        # Prompt Management for the agent's system prompt (stack semana19-ia): create, version and read prompts of this account.
        _declaracion(sid="PromptsDelAgentePorCfn", actions=[
            "bedrock:CreatePrompt", "bedrock:CreatePromptVersion", "bedrock:GetPrompt", "bedrock:UpdatePrompt",
            "bedrock:DeletePrompt", "bedrock:TagResource", "bedrock:UntagResource", "bedrock:ListTagsForResource"],
            resources=[f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:prompt/*"]),
        # Through Bedrock (prompts, the comparison agent) and AgentCore (the gateway and its policy engine, activity 7):
        # creating a resource encrypted with the base key needs the caller's grant and data key (gateway-encryption).
        _declaracion(sid="LlaveDeLosPromptsPorCfn", actions=["kms:Decrypt", "kms:Encrypt", "kms:GenerateDataKey*",
                                                             "kms:DescribeKey", "kms:CreateGrant"],
                     resources=[f"arn:{Aws.PARTITION}:kms:{REGION}:{Aws.ACCOUNT_ID}:key/*"],
                     conditions={"StringEquals": {"kms:ViaService": [f"bedrock.{REGION}.amazonaws.com",
                                                                     f"bedrock-agentcore.{REGION}.amazonaws.com"]}}),
        # The guardrail creator's function runs with its role (stack semana19-ia): CloudFormation passes it to Lambda.
        _declaracion(sid="PasarRolDelCreadorDeGuardrail", actions=["iam:PassRole"],
                     resources=[arn_iam("role/semana19-ia-*")],
                     conditions={"StringEquals": {"iam:PassedToService": "lambda.amazonaws.com"}}),
        # The guardrail creator's role (stack semana19-ia): its inline policies, tags and deletion, same shape as the base.
        # Week 20 (2026-11-23): #322 tagged every stack, and ia's first deploy with tags failed on iam:TagRole
        # (UnauthorizedTaggingOperation), as base did on 2026-11-21. Its TagRole call carries no boundary key.
        _declaracion(sid="PoliticasYAdjuntosDelRolDeIa", actions=[
            "iam:PutRolePolicy", "iam:DeleteRolePolicy", "iam:GetRolePolicy", "iam:ListRolePolicies",
            "iam:AttachRolePolicy", "iam:DetachRolePolicy", "iam:ListAttachedRolePolicies", "iam:ListRoleTags",
            "iam:TagRole", "iam:UntagRole"],
            resources=[arn_iam("role/semana19-ia-*")]),
        _declaracion(sid="BorrarRolDeIa", actions=["iam:DeleteRole", "iam:GetRole"],
                     resources=[arn_iam("role/semana19-ia-*")]),
        # Week 20, activity 2: the application inference profiles (stack semana19-ia). CreateInferenceProfile is
        # authorized on the new profile and on its source, the system profile and its foundation model (Service
        # Authorization Reference, bedrock.json); the tags go with the create call and with TagResource.
        _declaracion(sid="PerfilesDeAplicacionPorCfn", actions=[
            "bedrock:CreateInferenceProfile", "bedrock:DeleteInferenceProfile", "bedrock:GetInferenceProfile",
            "bedrock:TagResource", "bedrock:UntagResource", "bedrock:ListTagsForResource"],
            resources=[ARN_PERFILES_DE_APLICACION]),
        _declaracion(sid="OrigenDeLosPerfilesPorCfn", actions=["bedrock:CreateInferenceProfile",
                                                               "bedrock:GetInferenceProfile"],
                     # With RUTEO=r1 the router's new profiles copy their candidates (week 20, activity 4): without
                     # them semana19-ia was denied on 2026-11-28 ("Access denied ... ApplicationInferenceProfile").
                     resources=sorted({a for origen in {*perfiles_de_aplicacion().values(), *perfiles_del_ruteo()}
                                       for a in arns_en_el_limite(origen)})),
        # Activity 8, stack semana19-eval: the judge's bucket and its service role. Creating the role needs the
        # boundary (RolesConLimite); its inline policy and deletion carry no boundary key, so they are listed here.
        _declaracion(sid="BucketDelJuezPorCfn", actions=[
            "s3:CreateBucket", "s3:DeleteBucket", "s3:PutEncryptionConfiguration", "s3:GetEncryptionConfiguration",
            "s3:PutBucketPublicAccessBlock", "s3:GetBucketPublicAccessBlock", "s3:PutBucketPolicy", "s3:GetBucketPolicy",
            "s3:DeleteBucketPolicy", "s3:PutBucketTagging", "s3:GetBucketTagging", "s3:GetBucketLocation",
            "s3:PutBucketOwnershipControls", "s3:GetBucketOwnershipControls", "s3:PutLifecycleConfiguration",
            "s3:GetLifecycleConfiguration", "s3:ListBucket"],
            resources=[f"arn:{Aws.PARTITION}:s3:::semana19-eval-*"]),
        _declaracion(sid="RolDelJuezPorCfn", actions=[
            "iam:GetRole", "iam:DeleteRole", "iam:GetRolePolicy", "iam:PutRolePolicy", "iam:DeleteRolePolicy",
            "iam:ListRolePolicies", "iam:ListAttachedRolePolicies", "iam:ListRoleTags", "iam:TagRole", "iam:UntagRole"],
            resources=[arn_iam("role/semana19-eval-*")]),
    ]


def politica_ejecucion_computo() -> list[iam.PolicyStatement]:
    """Fourth execution policy of the bootstrap, for stack semana19-computo (Cognito, token table, approval state machine,
    HTTP API). Split out because the stack's calls do not fit the 6,144-character limit of the other policies."""
    region_api = f"arn:{Aws.PARTITION}:apigateway:{REGION}::"
    return [
        # HTTP API (API Gateway v2): the create call has no ARN yet, so the path is the only resource.
        _declaracion(sid="ApiHttpPorCfn", actions=[
            # Tags on an HTTP API are apigateway:POST/DELETE on /tags/*, and the stage handler also checks
            # apigateway:TagResource. ValidatePolicy calls TagResource and UntagResource INVALID_ACTION, but removing
            # them made semana19-computo fail with AccessDenied on 2026-11-21 (validar_politicas.RECHAZOS_DESMENTIDOS).
            "apigateway:GET", "apigateway:POST", "apigateway:PUT", "apigateway:PATCH", "apigateway:DELETE",
            "apigateway:TagResource", "apigateway:UntagResource"],
            resources=[f"{region_api}/apis", f"{region_api}/apis/*", f"{region_api}/tags/*"]),
        # Cognito pool, its client, resource servers and groups: created by CloudFormation, no ARN before creation.
        _declaracion(sid="CognitoPorCfn", actions=[
            "cognito-idp:CreateUserPool", "cognito-idp:UpdateUserPool", "cognito-idp:DeleteUserPool",
            "cognito-idp:DescribeUserPool", "cognito-idp:SetUserPoolMfaConfig", "cognito-idp:GetUserPoolMfaConfig",
            "cognito-idp:CreateUserPoolClient", "cognito-idp:UpdateUserPoolClient", "cognito-idp:DeleteUserPoolClient",
            "cognito-idp:DescribeUserPoolClient", "cognito-idp:CreateResourceServer", "cognito-idp:UpdateResourceServer",
            "cognito-idp:DeleteResourceServer", "cognito-idp:CreateGroup", "cognito-idp:UpdateGroup",
            "cognito-idp:DeleteGroup", "cognito-idp:GetGroup", "cognito-idp:TagResource", "cognito-idp:UntagResource",
            "cognito-idp:ListTagsForResource"],
            resources=["*"]),
        # Token table (DynamoDB) with the stack key: named by CloudFormation from the stack name.
        _declaracion(sid="TablaDeTokensPorCfn", actions=[
            "dynamodb:CreateTable", "dynamodb:UpdateTable", "dynamodb:DeleteTable", "dynamodb:DescribeTable",
            "dynamodb:UpdateTimeToLive", "dynamodb:DescribeTimeToLive", "dynamodb:TagResource",
            "dynamodb:UntagResource", "dynamodb:ListTagsOfResource", "dynamodb:DescribeContinuousBackups"],
            resources=[f"arn:{Aws.PARTITION}:dynamodb:{REGION}:{Aws.ACCOUNT_ID}:table/semana19-*"]),
        _declaracion(sid="LlaveDeLaTablaPorCfn", actions=["kms:CreateGrant", "kms:ListGrants", "kms:DescribeKey"],
                     resources=["*"],
                     conditions={"StringEquals": {"kms:ViaService": f"dynamodb.{REGION}.amazonaws.com"}}),
        # Roles of computo (names start with semana19-computo-, plus the approval state machine's fixed name, which the
        # boundary names for KMS since H10): CloudFormation reads and writes their inline and attached policies.
        # Creation still needs the boundary (RolesConLimite); these calls carry no boundary key, so they are listed
        # here, limited to this stack's role names. They cannot change the boundary.
        _declaracion(sid="RolesDeComputoPorCfn", actions=[
            "iam:GetRole", "iam:GetRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies", "iam:ListRoleTags",
            "iam:PutRolePolicy", "iam:DeleteRolePolicy", "iam:AttachRolePolicy", "iam:DetachRolePolicy",
            "iam:DeleteRole", "iam:UpdateAssumeRolePolicy", "iam:TagRole", "iam:UntagRole"],
            resources=[arn_iam("role/semana19-computo-*"), arn_iam(f"role/{ROL_MAQUINA_APROBACION}")]),
        # Access logs of the HTTP API: API Gateway enables delivery to the log group. Delivery actions have no ARN.
        _declaracion(sid="EntregaDeLogsDeApiPorCfn", actions=[
            "logs:CreateLogDelivery", "logs:DeleteLogDelivery", "logs:GetLogDelivery", "logs:UpdateLogDelivery",
            "logs:ListLogDeliveries", "logs:PutResourcePolicy", "logs:DescribeResourcePolicies"],
            resources=["*"]),
        # Approval state machine (Step Functions) named semana19-aprobacion.
        _declaracion(sid="MaquinaDeAprobacionPorCfn", actions=[
            "states:CreateStateMachine", "states:UpdateStateMachine", "states:DeleteStateMachine",
            "states:DescribeStateMachine", "states:TagResource", "states:UntagResource", "states:ListTagsForResource"],
            resources=[f"arn:{Aws.PARTITION}:states:{REGION}:{Aws.ACCOUNT_ID}:stateMachine:semana19-*"]),
        # The roles of computo's functions and state machine are created with the boundary (RolesConLimite in the
        # first policy); CloudFormation only passes them to Lambda and Step Functions.
        _declaracion(sid="PasarRolesDeComputoAFuncionesYMaquina", actions=["iam:PassRole"],
                     resources=[arn_iam("role/semana19-*")],
                     conditions={"StringEquals": {"iam:PassedToService": ["lambda.amazonaws.com",
                                                                         "states.amazonaws.com"]}}),
        # retry_attempts=0 on the agent (activity 9, #297) is an AWS::Lambda::EventInvokeConfig resource, whose handler
        # calls these. Without them semana19-computo failed and its rollback too (2026-11-21).
        _declaracion(sid="ConfigAsincronaDelAgente", actions=[
            "lambda:PutFunctionEventInvokeConfig", "lambda:GetFunctionEventInvokeConfig",
            "lambda:UpdateFunctionEventInvokeConfig", "lambda:DeleteFunctionEventInvokeConfig"],
            resources=[f"arn:{Aws.PARTITION}:lambda:{REGION}:{Aws.ACCOUNT_ID}:function:semana19-computo-FuncionAgente*"]),
    ]


def politica_ejecucion_agentes() -> list[iam.PolicyStatement]:
    """Fifth execution policy of the bootstrap (activity 7): the AgentCore Gateway with its Policy engine (stack
    semana19-gateway) and the Bedrock Agents comparison (stack semana19-agentes-comparacion). The roles of both stacks
    are created with the boundary by RolesConLimite (first policy); the Lambda permission for the agent by
    FuncionesDeCustomResourceDelProyecto. Actions from bedrock-agentcore/latest/devguide/policy-permissions.html and
    gateway-prerequisites-permissions.html; Bedrock Agents resource types from the Service Authorization Reference."""
    agentcore = f"arn:{Aws.PARTITION}:bedrock-agentcore:{REGION}:{Aws.ACCOUNT_ID}"
    bedrock = f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}"
    return [
        # The gateway, its target and its workload identity (named after the gateway). InvokeGateway: CreatePolicy
        # validates the Cedar actions against the gateway's tools with the caller's identity.
        _declaracion(sid="GatewayPorCfn", actions=[
            "bedrock-agentcore:CreateGateway", "bedrock-agentcore:UpdateGateway", "bedrock-agentcore:GetGateway",
            "bedrock-agentcore:DeleteGateway", "bedrock-agentcore:InvokeGateway",
            "bedrock-agentcore:CreateGatewayTarget", "bedrock-agentcore:UpdateGatewayTarget",
            "bedrock-agentcore:GetGatewayTarget", "bedrock-agentcore:DeleteGatewayTarget",
            "bedrock-agentcore:ListGatewayTargets", "bedrock-agentcore:SynchronizeGatewayTargets",
            "bedrock-agentcore:ManageResourceScopedPolicy", "bedrock-agentcore:ManageAdminPolicy",
            "bedrock-agentcore:CreateWorkloadIdentity", "bedrock-agentcore:GetWorkloadIdentity",
            "bedrock-agentcore:UpdateWorkloadIdentity", "bedrock-agentcore:DeleteWorkloadIdentity",
            "bedrock-agentcore:TagResource", "bedrock-agentcore:UntagResource",
            "bedrock-agentcore:ListTagsForResource"],
            resources=[f"{agentcore}:*gateway*"]),
        # The gateway's workload identity lives under the account's default directory: CreateWorkloadIdentity is
        # authorized on the directory itself (first gateway, 2026-11-18), the rest on the identity, named after the
        # gateway's ID (semana19-gateway-<suffix>).
        _declaracion(sid="IdentidadDelGatewayPorCfn", actions=[
            "bedrock-agentcore:CreateWorkloadIdentity", "bedrock-agentcore:GetWorkloadIdentity",
            "bedrock-agentcore:UpdateWorkloadIdentity", "bedrock-agentcore:DeleteWorkloadIdentity"],
            resources=[f"{agentcore}:workload-identity-directory/default",
                       f"{agentcore}:workload-identity-directory/default/workload-identity/{NOMBRE_GATEWAY}-*"]),
        _declaracion(sid="MotorDePoliticasPorCfn", actions=[
            "bedrock-agentcore:CreatePolicyEngine", "bedrock-agentcore:UpdatePolicyEngine",
            "bedrock-agentcore:GetPolicyEngine", "bedrock-agentcore:DeletePolicyEngine",
            "bedrock-agentcore:GetPolicyEngineSummary",
            "bedrock-agentcore:CreatePolicy", "bedrock-agentcore:UpdatePolicy", "bedrock-agentcore:GetPolicy",
            "bedrock-agentcore:DeletePolicy", "bedrock-agentcore:ListPolicies", "bedrock-agentcore:GetPolicySummary",
            "bedrock-agentcore:ListPolicySummaries",
            "bedrock-agentcore:TagResource", "bedrock-agentcore:UntagResource",
            "bedrock-agentcore:ListTagsForResource"],
            resources=[f"{agentcore}:policy-engine/*"]),
        # Bedrock Agents: CreateAgent has no resource type (Service Authorization Reference); the rest take the agent.
        _declaracion(sid="CrearAgentePorCfn", actions=["bedrock:CreateAgent"], resources=["*"]),
        _declaracion(sid="AgentePorCfn", actions=[
            "bedrock:UpdateAgent", "bedrock:GetAgent", "bedrock:DeleteAgent", "bedrock:PrepareAgent",
            "bedrock:CreateAgentActionGroup", "bedrock:UpdateAgentActionGroup", "bedrock:GetAgentActionGroup",
            "bedrock:DeleteAgentActionGroup", "bedrock:ListAgentActionGroups",
            "bedrock:CreateAgentAlias", "bedrock:UpdateAgentAlias", "bedrock:GetAgentAlias", "bedrock:DeleteAgentAlias",
            "bedrock:ListAgentAliases", "bedrock:ListAgentVersions", "bedrock:GetAgentVersion",
            "bedrock:DeleteAgentVersion", "bedrock:TagResource", "bedrock:UntagResource",
            "bedrock:ListTagsForResource"],
            resources=[f"{bedrock}:agent/*", f"{bedrock}:agent-alias/*"]),
        # The agent's model and guardrail are read when the agent is created and prepared.
        _declaracion(sid="ModeloYGuardrailDelAgentePorCfn", actions=[
            "bedrock:GetInferenceProfile", "bedrock:GetFoundationModel", "bedrock:GetGuardrail"],
            resources=[*arns_modelo_del_agente(), f"{bedrock}:guardrail/*"]),
        # The roles of both stacks: their inline policies and deletion. These calls carry no boundary key, so they
        # are listed here, limited to the two stacks' role names (creation still needs the boundary: RolesConLimite).
        _declaracion(sid="RolesDeActividad7PorCfn", actions=[
            "iam:GetRole", "iam:GetRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies", "iam:ListRoleTags",
            "iam:PutRolePolicy", "iam:DeleteRolePolicy", "iam:DeleteRole", "iam:UpdateAssumeRolePolicy", "iam:TagRole",
            "iam:UntagRole"],
            resources=[arn_iam("role/semana19-gateway-*"), arn_iam("role/semana19-agentes-comparacion-*")]),
        _declaracion(sid="PasarRolesAAgentCoreYBedrock", actions=["iam:PassRole"],
                     resources=[arn_iam("role/semana19-*")],
                     conditions={"StringEquals": {"iam:PassedToService": ["bedrock-agentcore.amazonaws.com",
                                                                         "bedrock.amazonaws.com"]}}),
    ]


def politica_ejecucion_datos() -> list[iam.PolicyStatement]:
    """Second execution policy (6144-character limit per managed policy): what CloudFormation calls for stack datos."""
    return [
        # --- stack semana19-datos (activity 4): what CloudFormation calls while creating and deleting its resources.
        _declaracion(sid="SecretoDeLaBdPorCfn", actions=[
            "secretsmanager:CreateSecret", "secretsmanager:UpdateSecret", "secretsmanager:DeleteSecret",
            "secretsmanager:DescribeSecret", "secretsmanager:TagResource", "secretsmanager:UntagResource", "secretsmanager:GetResourcePolicy",
            "secretsmanager:PutResourcePolicy", "secretsmanager:DeleteResourcePolicy"], resources=["*"]),
        _declaracion(sid="ContrasenaGeneradaPorCfn", actions=["secretsmanager:GetRandomPassword"], resources=["*"]),
        # The attachment writes the connection details into the generated secret (PutSecretValue); same prefix.
        _declaracion(sid="EscribirSecretoDeLaBdPorCfn", actions=["secretsmanager:PutSecretValue",
                                                                 "secretsmanager:UpdateSecretVersionStage"],
                     resources=[f"arn:{Aws.PARTITION}:secretsmanager:{REGION}:{Aws.ACCOUNT_ID}:secret:semana19datos*"]),
        # RDS reads the generated secret to apply the master password; the secret name starts with semana19datos.
        _declaracion(sid="LeerSecretoDeLaBdPorCfn", actions=["secretsmanager:GetSecretValue"],
                     resources=[f"arn:{Aws.PARTITION}:secretsmanager:{REGION}:{Aws.ACCOUNT_ID}:secret:semana19datos*"]),
        _declaracion(sid="BaseDeDatosPostgresPorCfn", actions=[
            "rds:CreateDBInstance", "rds:DeleteDBInstance", "rds:ModifyDBInstance", "rds:AddTagsToResource",
            "rds:RemoveTagsFromResource", "rds:ListTagsForResource", "rds:CreateDBSubnetGroup",
            "rds:DeleteDBSubnetGroup", "rds:ModifyDBSubnetGroup"],
            resources=[f"arn:{Aws.PARTITION}:rds:{REGION}:{Aws.ACCOUNT_ID}:db:semana19-datos*",
                       f"arn:{Aws.PARTITION}:rds:{REGION}:{Aws.ACCOUNT_ID}:subgrp:semana19-datos*"]),
        _declaracion(sid="DescribirRdsPorCfn", actions=["rds:DescribeDBInstances", "rds:DescribeDBSubnetGroups"],
                     resources=["*"]),
        _declaracion(sid="LlaveParaRdsYSecretos", actions=[
            "kms:CreateGrant", "kms:ListGrants", "kms:DescribeKey"], resources=["*"],
            conditions={"StringEquals": {"kms:ViaService": [f"rds.{REGION}.amazonaws.com",
                                                             f"secretsmanager.{REGION}.amazonaws.com"]}}),
        _declaracion(sid="BucketDocsKbPorCfn", actions=[
            "s3:CreateBucket", "s3:DeleteBucket", "s3:PutEncryptionConfiguration",
            "s3:GetEncryptionConfiguration", "s3:PutBucketVersioning",
            "s3:GetBucketVersioning", "s3:PutBucketPublicAccessBlock", "s3:GetBucketPublicAccessBlock",
            "s3:PutBucketPolicy", "s3:GetBucketPolicy", "s3:DeleteBucketPolicy", "s3:PutBucketTagging",
            "s3:GetBucketTagging", "s3:GetBucketLocation", "s3:GetBucketAcl", "s3:PutBucketOwnershipControls",
            "s3:GetBucketOwnershipControls", "s3:ListBucket", "s3:ListBucketVersions", "s3:DeleteObject",
            "s3:DeleteObjectVersion"],
            resources=[f"arn:{Aws.PARTITION}:s3:::semana19-datos*"]),
        _declaracion(sid="VectoresKbPorCfn", actions=[
            "s3vectors:CreateVectorBucket", "s3vectors:GetVectorBucket", "s3vectors:DeleteVectorBucket",
            "s3vectors:CreateIndex", "s3vectors:GetIndex", "s3vectors:DeleteIndex", "s3vectors:ListIndexes",
            "s3vectors:TagResource", "s3vectors:UntagResource", "s3vectors:ListTagsForResource"],
            resources=[f"arn:{Aws.PARTITION}:s3vectors:{REGION}:{Aws.ACCOUNT_ID}:bucket/semana19-kb-*",
                       f"arn:{Aws.PARTITION}:s3vectors:{REGION}:{Aws.ACCOUNT_ID}:bucket/semana19-kb-*/index/*"]),
        # CreateKnowledgeBase is authorized against '*': the knowledge base has no ARN before it exists.
        _declaracion(sid="CrearKnowledgeBasePorCfn", actions=["bedrock:CreateKnowledgeBase"], resources=["*"]),
        _declaracion(sid="KnowledgeBasePorCfn", actions=[
            "bedrock:GetKnowledgeBase", "bedrock:UpdateKnowledgeBase",
            "bedrock:DeleteKnowledgeBase", "bedrock:CreateDataSource", "bedrock:GetDataSource",
            "bedrock:UpdateDataSource", "bedrock:DeleteDataSource", "bedrock:ListDataSources",
            "bedrock:TagResource", "bedrock:UntagResource", "bedrock:ListTagsForResource"],
            resources=[f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:knowledge-base/*"]),
        _declaracion(sid="RolesDelDatosPorCfn", actions=[
            "iam:GetRole", "iam:DeleteRole", "iam:GetRolePolicy", "iam:PutRolePolicy", "iam:DeleteRolePolicy",
            "iam:AttachRolePolicy", "iam:DetachRolePolicy", "iam:ListRolePolicies",
            "iam:ListAttachedRolePolicies", "iam:ListRoleTags", "iam:TagRole", "iam:UntagRole"],
            resources=[arn_iam("role/semana19-kb"), arn_iam("role/semana19-datos-*")]),
        _declaracion(sid="PasarRolesDelDatosAKbYLambda", actions=["iam:PassRole"],
                     resources=[arn_iam("role/semana19-kb"), arn_iam("role/semana19-datos-*")],
                     conditions={"StringEquals": {"iam:PassedToService": [
                         "bedrock.amazonaws.com", "lambda.amazonaws.com"]}}),
        _declaracion(sid="ConcurrenciaDelCargador", actions=[
            "lambda:PutFunctionConcurrency", "lambda:DeleteFunctionConcurrency",
            "lambda:GetFunctionConcurrency"],
            resources=[f"arn:{Aws.PARTITION}:lambda:{REGION}:{Aws.ACCOUNT_ID}:function:semana19-*"]),
    ]


def suprimir_iam5(constructo, sids: list[str]) -> None:
    """cdk-nag suppression for IAM5 under this construct; the reason is the register entry for each Sid. No Sids, no
    suppression."""
    if not sids:
        return
    razon = " | ".join(f"{s}: {EXCEPCIONES[s]}" for s in sids)
    NagSuppressions.add_resource_suppressions(
        constructo, [NagPackSuppression(id="AwsSolutions-IAM5", reason=razon)], apply_to_children=True)


def saltar_checkov(constructo, omisiones: dict[str, str]) -> None:
    """checkov skip with a reason, merged with any cdk-nag metadata already on the resource."""
    recurso = constructo.node.default_child if hasattr(constructo.node, "default_child") and constructo.node.default_child else constructo
    md = dict(recurso.cfn_options.metadata or {})
    checkov = dict(md.get("checkov", {}))
    lista = list(checkov.get("skip", []))
    for regla, comentario in omisiones.items():
        lista.append({"id": regla, "comment": comentario})
    checkov["skip"] = lista
    md["checkov"] = checkov
    recurso.cfn_options.metadata = md


@jsii.implements(IAspect)
class AplicarLimite:
    """Every CfnRole in the stack gets the permission boundary (also the roles CDK generates for custom resources).
    In the stack that creates the boundary policy (semana19-control), each role also waits for that policy."""

    def visit(self, node):
        # CDK's own custom resource roles are generic CfnResource nodes, so match by type, not by class.
        if getattr(node, "cfn_resource_type", None) == "AWS::IAM::Role":
            node.add_property_override("PermissionsBoundary", ARN_LIMITE)
            # The boundary is a built ARN, not a Ref, so CloudFormation infers no order. Week 20, activity 9,
            # 2026-12-09: control from scratch created RolPronostico first, got a 404 on semana19-limite and rolled back.
            politica = Stack.of(node).node.try_find_child(ID_LIMITE)
            if isinstance(politica, iam.ManagedPolicy):
                node.add_resource_dependency(politica.node.default_child)


@jsii.implements(IAspect)
class RetencionDeLogs:
    """A log group without retention gets the profile's default. The test fails if any stays without one."""

    def visit(self, node):
        if isinstance(node, logs.CfnLogGroup) and node.retention_in_days is None:
            node.retention_in_days = CFG["retencion_logs_dias"]


def retirar_permiso_amplio_de_entrega_de_logs(llave: kms.Key) -> None:
    """Week 21, activity 7 (H7): CDK's StateMachine adds kms:Decrypt* on the key for delivery.logs.amazonaws.com with
    no condition, which would bypass the account and source conditions of DeliveryDeLogsDescifra. Remove exactly
    that generated statement; the scoped statement stays. Fails closed if CDK changes the generated shape."""
    cfn_llave = llave.node.default_child
    documento = Stack.of(llave).resolve(cfn_llave.key_policy)
    declaraciones = documento["Statement"]
    amplios = [d for d in declaraciones if d.get("Effect") == "Allow" and d.get("Action") == "kms:Decrypt*"
               and d.get("Principal") == {"Service": "delivery.logs.amazonaws.com"} and "Condition" not in d]
    if len(amplios) != 1:
        raise RuntimeError("CDK's unconditional delivery.logs grant was not found exactly once")
    cfn_llave.key_policy = {**documento, "Statement": [d for d in declaraciones if d != amplios[0]]}


def contexto_de_logs_con_arn_like(rol: iam.Role) -> None:
    """CDK grants a state machine's role kms:GenerateDataKey with StringEquals on kms:EncryptionContext:SourceArn =
    arn:...:logs:<region>:<account>:*. That value is a pattern, so the operator becomes ArnLike."""
    politica = rol.node.find_child("DefaultPolicy").node.default_child
    declaraciones = Stack.of(rol).resolve(politica.policy_document)["Statement"]
    (i,) = [n for n, d in enumerate(declaraciones)
            if "kms:EncryptionContext:SourceArn" in d.get("Condition", {}).get("StringEquals", {})]
    valor = declaraciones[i]["Condition"]["StringEquals"]["kms:EncryptionContext:SourceArn"]
    politica.add_property_deletion_override(f"PolicyDocument.Statement.{i}.Condition.StringEquals")
    politica.add_property_override(f"PolicyDocument.Statement.{i}.Condition.ArnLike",
                                   {"kms:EncryptionContext:SourceArn": valor})


@jsii.implements(IAspect)
class VariablesConLaLlave:
    """Week 20, activity 6 (H10): every function of the stack keeps its environment variables under the project key,
    not the AWS managed key aws/lambda. Lambda creates a grant with the deployer's permissions (the key policy's
    RolesConNombre); the execution role needs nothing (lambda/latest/dg/configuration-envvars-encryption.html)."""

    def __init__(self, llave_arn: str) -> None:
        self._llave_arn = llave_arn

    def visit(self, node):
        if isinstance(node, lambda_.CfnFunction):
            node.kms_key_arn = self._llave_arn


class Control(Stack):
    """No assets and no BootstrapVersion parameter: it is deployed before the bootstrap exists."""

    def __init__(self, scope: Construct, id: str, **kwargs):
        super().__init__(scope, id, synthesizer=cdk.LegacyStackSynthesizer(), **kwargs)
        correo = CfnParameter(self, "CorreoAlerta", type="String", default="",
                              description="Alert email (passed at deploy time with ALERTA_EMAIL; it is not in the repo).")
        bootstrap = CfnParameter(self, "BootstrapCreado", type="String", default="false",
                                 allowed_values=["true", "false"],
                                 description="true when the s19 bootstrap already exists: the action also freezes the cdk-s19-* roles.")
        hay_bootstrap = cdk.CfnCondition(self, "HayBootstrap", expression=cdk.Fn.condition_equals(
            bootstrap.value_as_string, "true"))
        roles_congelados = cdk.Token.as_list(cdk.Fn.condition_if(
            hay_bootstrap.logical_id,
            [DESPLIEGUE, f"cdk-s19-deploy-role-{Aws.ACCOUNT_ID}-{REGION}", f"cdk-s19-cfn-exec-role-{Aws.ACCOUNT_ID}-{REGION}"],
            [DESPLIEGUE]))

        limite = iam.ManagedPolicy(self, ID_LIMITE, managed_policy_name=LIMITE, statements=politica_limite(),
                                   description="Permission boundary of every role created by the week 19 stacks.")
        congelar = iam.ManagedPolicy(self, "Congelar", managed_policy_name=CONGELAR,
                                     statements=politica_congelar(),
                                     description="Attached by the budget action at 100%. Denies create and update only.")
        ejecucion = iam.ManagedPolicy(self, "EjecucionCfn", managed_policy_name=EJECUCION_CFN,
                                      statements=politica_ejecucion_cfn(),
                                      description="CloudFormation execution policies of the CDK bootstrap (not AdministratorAccess).")
        ejecucion_datos = iam.ManagedPolicy(self, "EjecucionCfnDatos", managed_policy_name=EJECUCION_CFN_DATOS,
                                            statements=politica_ejecucion_datos(),
                                            description="Second CloudFormation execution policy: stack semana19-datos (activity 4).")
        ejecucion_ia = iam.ManagedPolicy(self, "EjecucionCfnIa", managed_policy_name=EJECUCION_CFN_IA,
                                         statements=politica_ejecucion_ia(),
                                         description="Third CloudFormation execution policy: stacks semana19-ia (prompts, guardrail creator), split from semana19-cfn-exec.")

        ejecucion_computo = iam.ManagedPolicy(
            self, "EjecucionCfnComputo", managed_policy_name=EJECUCION_CFN_COMPUTO,
            statements=politica_ejecucion_computo(),
            description="Fourth CloudFormation execution policy: stack semana19-computo (approval workflow, Cognito, HTTP API).")

        ejecucion_agentes = iam.ManagedPolicy(
            self, "EjecucionCfnAgentes", managed_policy_name=EJECUCION_CFN_AGENTES,
            statements=politica_ejecucion_agentes(),
            description="Fifth CloudFormation execution policy: stacks semana19-gateway and semana19-agentes-comparacion (activity 7).")

        despliegue = iam.Role(
            self, "Despliegue", role_name=DESPLIEGUE,
            assumed_by=iam.ArnPrincipal(arn_iam(f"user/{OPERADOR}")),
            max_session_duration=Duration.hours(1),
            description="Deploy role: the only one that can assume the CDK roles; creates roles only with the boundary.")
        despliegue.add_to_principal_policy(_declaracion(sid="AsumirRolesCdk", actions=["sts:AssumeRole"],
                                                        resources=[arn_iam(f"role/{PREFIJO_ROLES_CDK}*")]))
        despliegue.add_to_principal_policy(_declaracion(sid="LeerCloudFormation", actions=[
            "cloudformation:Describe*", "cloudformation:Get*", "cloudformation:List*"], resources=["*"]))
        despliegue.add_to_principal_policy(_declaracion(sid="CrearRolesSoloConLimite", actions=["iam:CreateRole"],
                                                        resources=[arn_iam("role/semana19-*")],
                                                        conditions={"StringEquals": {"iam:PermissionsBoundary": ARN_LIMITE}}))
        despliegue.add_to_principal_policy(_declaracion(
            sid="NoQuitarNiCambiarElLimite", effect=iam.Effect.DENY, actions=[
                "iam:DeleteRolePermissionsBoundary", "iam:PutRolePermissionsBoundary"],
            resources=[arn_iam("role/semana19-*")]))
        despliegue.add_to_principal_policy(_declaracion(
            sid="NoModificarLaPoliticaDelLimiteNiDeLaCongelacion", effect=iam.Effect.DENY, actions=[
                "iam:CreatePolicyVersion", "iam:DeletePolicy", "iam:DeletePolicyVersion",
                "iam:SetDefaultPolicyVersion"],
            resources=[ARN_LIMITE, ARN_CONGELAR, ARN_EJECUCION_CFN, ARN_EJECUCION_CFN_DATOS, ARN_EJECUCION_CFN_IA,
                       ARN_EJECUCION_CFN_COMPUTO, ARN_EJECUCION_CFN_AGENTES]))
        despliegue.add_to_principal_policy(_declaracion(
            sid="NoModificarseASiMismo", effect=iam.Effect.DENY, actions=[
                "iam:UpdateAssumeRolePolicy", "iam:PutRolePolicy", "iam:AttachRolePolicy", "iam:DetachRolePolicy",
                "iam:DeleteRole", "iam:PutRolePermissionsBoundary", "iam:DeleteRolePermissionsBoundary"],
            resources=[ARN_DESPLIEGUE]))

        rol_presupuesto = iam.Role(
            self, "RolPresupuesto", role_name=ROL_PRESUPUESTO,
            assumed_by=iam.ServicePrincipal("budgets.amazonaws.com",
                                            conditions={"StringEquals": {"aws:SourceAccount": Aws.ACCOUNT_ID}}),
            description="Execution role of the budget action: attaches the freeze policy to the deploy role only.")
        rol_presupuesto.add_to_principal_policy(_declaracion(
            sid="CongelarSoloElRolDeDespliegue", actions=["iam:AttachRolePolicy", "iam:DetachRolePolicy"],
            resources=[ARN_DESPLIEGUE]))

        destinatario = [budgets.CfnBudget.SubscriberProperty(address=correo.value_as_string, subscription_type="EMAIL")]

        presupuesto = budgets.CfnBudget(
            self, "Presupuesto",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_name=PRESUPUESTO,
                budget_limit=budgets.CfnBudget.SpendProperty(amount=PRESUPUESTO_USD, unit="USD"),
                time_unit="MONTHLY", budget_type="COST",
                cost_filters={"TagKeyValue": [ETIQUETA_COSTO]},
                cost_types=budgets.CfnBudget.CostTypesProperty(
                    include_tax=True, include_subscription=True, use_blended=False, include_refund=False,
                    include_credit=False, include_upfront=True, include_recurring=True,
                    include_other_subscription=True, include_support=True, include_discount=True,
                    use_amortized=False)),
            notifications_with_subscribers=[
                budgets.CfnBudget.NotificationWithSubscribersProperty(
                    notification=budgets.CfnBudget.NotificationProperty(
                        comparison_operator="GREATER_THAN", notification_type=tipo, threshold=umbral,
                        threshold_type="PERCENTAGE"),
                    subscribers=destinatario)
                for tipo, umbral in [("ACTUAL", 50), ("ACTUAL", 100), ("FORECASTED", 100)]])

        budgets.CfnBudgetsAction(
            self, "AccionPresupuesto", budget_name=PRESUPUESTO, notification_type="ACTUAL",
            action_type="APPLY_IAM_POLICY",
            action_threshold=budgets.CfnBudgetsAction.ActionThresholdProperty(type="PERCENTAGE", value=100),
            definition=budgets.CfnBudgetsAction.DefinitionProperty(
                iam_action_definition=budgets.CfnBudgetsAction.IamActionDefinitionProperty(
                    policy_arn=congelar.managed_policy_arn, roles=roles_congelados)),
            execution_role_arn=rol_presupuesto.role_arn, approval_model="AUTOMATIC",
            subscribers=[budgets.CfnBudgetsAction.SubscriberProperty(address=correo.value_as_string,
                                                                     type="EMAIL")])
        presupuesto.add_dependency(rol_presupuesto.node.default_child)
        alertas(self, correo)

        suprimir_iam5(limite, ["LogsDelLimite", "SinArnDelLimite", "CdkAssumeRoles",
                               "DocsDatosLeerYListar", "DocsDatosEscribir",
                               "IndiceKbDatos", "SecretoBdLeer", "KmsViaServiciosDelLimite", "BucketDelJuezDelLimite",
                               ])
        saltar_checkov(limite, {"CKV_AWS_111": "Default SG reads and revocations with no ARN, and names by prefix semana19-*/cdk-s19-*; see EXCEPCIONES."})
        suprimir_iam5(ejecucion, ["VpcYRedes", "LlavesKms", "GruposDeLogs", "DescribirGruposDeLogs",
                                  "FuncionesDeCustomResourceDelProyecto", "RolesConLimite"])
        saltar_checkov(ejecucion_datos, {
            "CKV_AWS_111": "Creation of the data stack's resources with no prior ARN (secret, database, buckets, Knowledge Base); see EXCEPCIONES.",
            "CKV_AWS_109": "Roles semana19-kb and semana19-datos-* with no boundary condition on the management actions: the roles are created with semana19-limite (applied by the Aspect), and iam:PassRole only to bedrock and lambda."})
        suprimir_iam5(ejecucion_datos, ["SecretoDeLaBdPorCfn", "ContrasenaGeneradaPorCfn", "LeerSecretoDeLaBdPorCfn", "EscribirSecretoDeLaBdPorCfn", "DescribirRdsPorCfn",
                                        "LlaveParaRdsYSecretos", "BaseDeDatosPostgresPorCfn", "BucketDocsKbPorCfn",
                                        "VectoresKbPorCfn", "KnowledgeBasePorCfn", "CrearKnowledgeBasePorCfn",
                                        "RolesDelDatosPorCfn", "PasarRolesDelDatosAKbYLambda", "ConcurrenciaDelCargador"])
        saltar_checkov(ejecucion, {
            "CKV_AWS_111": "Creation of the project's resources with no prior ARN (VPC, keys, groups); see EXCEPCIONES.",
            "CKV_AWS_109": "Role management limited to semana19-* names and always with the boundary (iam:PermissionsBoundary condition); see EXCEPCIONES."})
        suprimir_iam5(ejecucion_ia, ["PromptsDelAgentePorCfn", "LlaveDeLosPromptsPorCfn", "PasarRolDelCreadorDeGuardrail",
                                     "PoliticasYAdjuntosDelRolDeIa", "BorrarRolDeIa"])
        suprimir_iam5(ejecucion_computo, ["ApiHttpPorCfn", "CognitoPorCfn", "TablaDeTokensPorCfn", "LlaveDeLaTablaPorCfn",
                                          "RolesDeComputoPorCfn",
                                          "EntregaDeLogsDeApiPorCfn",
                                          "MaquinaDeAprobacionPorCfn", "PasarRolesDeComputoAFuncionesYMaquina"])
        saltar_checkov(ejecucion_computo, {
            "CKV_AWS_111": "Writes on '*' only where AWS accepts no prior ARN: creating the Cognito pool (CognitoPorCfn), "
                           "HTTP API log delivery (EntregaDeLogsDeApiPorCfn) and key grants through DynamoDB "
                           "(LlaveDeLaTablaPorCfn, with kms:ViaService); see EXCEPCIONES."})
        suprimir_iam5(ejecucion_agentes, ["GatewayPorCfn", "IdentidadDelGatewayPorCfn", "MotorDePoliticasPorCfn", "CrearAgentePorCfn", "AgentePorCfn",
                                          "ModeloYGuardrailDelAgentePorCfn", "PasarRolesAAgentCoreYBedrock",
                                          "RolesDeActividad7PorCfn"])
        saltar_checkov(ejecucion_agentes, {
            "CKV_AWS_111": "CreateAgent with no resource type (Service Authorization Reference) and AgentCore resources with no prior ID; see EXCEPCIONES."})
        suprimir_iam5(despliegue, ["AsumirRolesCdk", "LeerCloudFormation", "CrearRolesSoloConLimite",
                                   "NoQuitarNiCambiarElLimite"])
        cdk.CfnOutput(self, "ArnLimite", value=limite.managed_policy_arn)
        cdk.CfnOutput(self, "ArnDespliegue", value=despliegue.role_arn)
        cdk.CfnOutput(self, "ArnCongelar", value=congelar.managed_policy_arn)
        cdk.CfnOutput(self, "ArnEjecucionCfn", value=ejecucion.managed_policy_arn)
        cdk.CfnOutput(self, "ArnEjecucionCfnDatos", value=ejecucion_datos.managed_policy_arn)
        cdk.CfnOutput(self, "ArnEjecucionCfnIa", value=ejecucion_ia.managed_policy_arn)
        cdk.CfnOutput(self, "ArnEjecucionCfnComputo", value=ejecucion_computo.managed_policy_arn)
        cdk.CfnOutput(self, "ArnEjecucionCfnAgentes", value=ejecucion_agentes.managed_policy_arn)


class Base(Stack):
    def __init__(self, scope: Construct, id: str, **kwargs):
        super().__init__(scope, id, **kwargs)
        region = self.region
        cuenta = self.account

        llave = kms.Key(
            self, "Llave", alias="alias/semana19", enable_key_rotation=True,
            removal_policy=BORRADO, pending_window=Duration.days(CFG["ventana_borrado_llave_dias"]),
            description="Week 19 customer managed key: logs and the stack's data.",
            policy=iam.PolicyDocument(statements=[
                _declaracion(sid="RaizDeLaCuenta", actions=["kms:*"],
                             principals=[iam.ArnPrincipal(f"arn:{Aws.PARTITION}:iam::{cuenta}:root")],
                             resources=["*"]),
                _declaracion(sid="RolesConNombre", actions=[
                    "kms:Encrypt", "kms:Decrypt", "kms:ReEncryptFrom", "kms:ReEncryptTo", "kms:GenerateDataKey",
                    "kms:GenerateDataKeyWithoutPlaintext", "kms:DescribeKey", "kms:CreateGrant", "kms:ListGrants"],
                    principals=[iam.ArnPrincipal(f"arn:{Aws.PARTITION}:iam::{cuenta}:role/{DESPLIEGUE}"),
                                iam.ArnPrincipal(f"arn:{Aws.PARTITION}:iam::{cuenta}:role/cdk-s19-cfn-exec-role-{cuenta}-{region}")],
                    resources=["*"]),
                # Step Functions log delivery (state machine logs to an encrypted group) is performed by the delivery service.
                # Week 21, activity 7 (H7): only for this account's own log deliveries (confused deputy). The condition
                # pair is the one AWS gives delivery.logs on the log group (AWS-logs-infrastructure-V2-CloudWatchLogs.html,
                # read 2026-12-18); that it also holds for the key is checked live in round 2.
                _declaracion(sid="DeliveryDeLogsDescifra", actions=["kms:Decrypt"], resources=["*"],
                             principals=[iam.ServicePrincipal("delivery.logs.amazonaws.com")],
                             conditions={"StringEquals": {"aws:SourceAccount": cuenta},
                                         "ArnLike": {"aws:SourceArn": f"arn:{Aws.PARTITION}:logs:{region}:{cuenta}:*"}}),
                _declaracion(sid="LogsDelProyectoConLaLlave", actions=[
                    "kms:Encrypt", "kms:Decrypt", "kms:ReEncryptFrom", "kms:ReEncryptTo", "kms:GenerateDataKey",
                    "kms:GenerateDataKeyWithoutPlaintext"],
                    principals=[iam.ServicePrincipal(f"logs.{region}.amazonaws.com")],
                    resources=["*"],
                    conditions={"ArnLike": {"kms:EncryptionContext:aws:logs:arn":
                                            f"arn:{Aws.PARTITION}:logs:{region}:{cuenta}:log-group:{PREFIJO_LOGS}*"}}),
                # Activity 9: DescribeKey carries no encryption context, so the condition above was never evaluated for
                # it (ValidatePolicy: UNSUPPORTED_ACTION_FOR_CONDITION_KEY). Its own statement states what was in
                # effect: CloudWatch Logs may read the key's metadata, nothing else.
                _declaracion(sid="LogsDelProyectoDescribeLaLlave", actions=["kms:DescribeKey"],
                             principals=[iam.ServicePrincipal(f"logs.{region}.amazonaws.com")], resources=["*"]),
                # Week 20, activity 6 (H10): S3 Vectors maintains the index of the project's vector buckets in the
                # background; statement as in s3-vectors-data-encryption.html (read 2026-12-02), bucket name narrowed.
                _declaracion(sid="S3VectorsMantieneElIndice", actions=["kms:Decrypt"], resources=["*"],
                             principals=[iam.ServicePrincipal("indexing.s3vectors.amazonaws.com")],
                             conditions={
                                 "ArnLike": {"aws:SourceArn": f"arn:{Aws.PARTITION}:s3vectors:{region}:{cuenta}:bucket/semana19-kb-*"},
                                 "StringEquals": {"aws:SourceAccount": cuenta},
                                 "ForAnyValue:StringEquals": {"kms:EncryptionContextKeys": ["aws:s3vectors:arn",
                                                                                            "aws:s3vectors:resource-id"]}}),
            ]))

        grupo = logs.CfnLogGroup(
            self, "GrupoFlowLogs", log_group_name=GRUPO_FLOW_LOGS,
            retention_in_days=CFG["retencion_flow_logs_dias"], kms_key_id=llave.key_arn)
        grupo.apply_removal_policy(BORRADO)

        # No KMS permission here, on purpose. CloudTrail shows this role denied kms:GenerateDataKey on the base key
        # (session vpc-flow-logging; 2026-11-18 and twice on 2026-11-20), yet delivery never stopped: the group's
        # IncomingBytes metric was nonzero every day from 2026-11-13 to 2026-11-20 (11,722,093 bytes on 2026-11-18,
        # the day of the denial). CloudWatch Logs encrypts the group through the key policy, and the VPC guide's role
        # policy (flow-logs-iam-role.html) asks for no KMS action. Granting one would only silence that CloudTrail line.
        rol_flow = iam.Role(
            self, "RolFlowLogs", role_name="semana19-flow-logs",
            assumed_by=iam.ServicePrincipal("vpc-flow-logs.amazonaws.com",
                                            conditions={"StringEquals": {"aws:SourceAccount": cuenta}}),
            description="Writes the VPC flow logs to their log group only.")
        rol_flow.add_to_principal_policy(_declaracion(
            sid="EscribirSoloEnSuGrupo", actions=["logs:CreateLogStream", "logs:PutLogEvents"],
            resources=[f"arn:{Aws.PARTITION}:logs:{region}:{cuenta}:log-group:{GRUPO_FLOW_LOGS}:*"]))
        rol_flow.add_to_principal_policy(_declaracion(
            sid="DescribirGruposParaFlowLogs", actions=["logs:DescribeLogGroups", "logs:DescribeLogStreams"],
            resources=["*"]))

        red = ec2.Vpc(
            self, "Red", ip_addresses=ec2.IpAddresses.cidr("10.19.0.0/16"),
            availability_zones=[f"{REGION}{letra}" for letra in "abc"[:max(2, CFG["azs"])]],
            nat_gateways=0,
            restrict_default_security_group=True,
            subnet_configuration=[ec2.SubnetConfiguration(
                name="privada", subnet_type=ec2.SubnetType.PRIVATE_ISOLATED, cidr_mask=24)])
        red.add_flow_log("FlujosDeLaRed", destination=ec2.FlowLogDestination.to_cloud_watch_logs(
            logs.LogGroup.from_log_group_arn(self, "GrupoFlowLogsRef", grupo.attr_arn), rol_flow),
            traffic_type=ec2.FlowLogTrafficType.ALL)

        # Week 20, activity 6 (H10): CDK's function that empties the default security group had no log group in the
        # template, so the Lambda runtime created one without the key. It writes to a project group instead.
        grupo_sg = logs.LogGroup(self, "LogsRestringirSg", log_group_name=f"{PREFIJO_LOGS}base/restringir-sg",
                                 retention=logs.RetentionDays.ONE_WEEK, encryption_key=llave, removal_policy=BORRADO)
        manejador_sg = self.node.find_child("Custom::VpcRestrictDefaultSGCustomResourceProvider").node.find_child("Handler")
        manejador_sg.add_property_override("LoggingConfig", {"LogGroup": grupo_sg.log_group_name})
        manejador_sg.add_dependency(grupo_sg.node.default_child)

        self.red = red
        self.llave = llave
        subredes_privadas = red.isolated_subnets
        tablas = [s.route_table.route_table_id for s in subredes_privadas]
        ids_subredes = [s.subnet_id for s in subredes_privadas]
        ids_una_az = ids_subredes[:CFG["azs"]]  # ADR 0006: 1 AZ in lab, 3 in prod

        sg_herramientas = ec2.SecurityGroup(
            self, "SgHerramientas", vpc=red, allow_all_outbound=False,
            description="Tools Lambda (activity 6). Empty in activity 3: no rules.")

        sg_endpoints = ec2.SecurityGroup(
            self, "SgEndpoints", vpc=red, allow_all_outbound=False,
            description="Interface endpoints: HTTPS only from the tools Lambda security group.")
        sg_endpoints.add_ingress_rule(sg_herramientas, ec2.Port.tcp(443), "HTTPS desde la Lambda de herramientas")
        self.sg_endpoints = sg_endpoints

        politica_cuenta = {"Version": "2012-10-17", "Statement": [{
            "Sid": "SoloLaCuenta", "Effect": "Allow", "Principal": "*", "Action": "*", "Resource": "*",
            "Condition": {"StringEquals": {"aws:PrincipalAccount": cuenta}}}]}

        # Week 21, activity 7 (H12): S3 also limits the bucket owner, so a compromised VPC function cannot copy data to
        # another account's bucket. No AWS-owned bucket is needed here: no VPC function backs a custom resource (the
        # one case that answers CloudFormation through an AWS bucket); test_infra_cifrado.py pins that.
        politica_s3 = {"Version": "2012-10-17", "Statement": [{
            "Sid": "SoloLaCuentaYSusBuckets", "Effect": "Allow", "Principal": "*", "Action": "*", "Resource": "*",
            "Condition": {"StringEquals": {"aws:PrincipalAccount": cuenta, "aws:ResourceAccount": cuenta}}}]}

        ec2.CfnVPCEndpoint(
            self, "EndpointS3", vpc_id=red.vpc_id, service_name=f"com.amazonaws.{region}.s3",
            vpc_endpoint_type="Gateway", route_table_ids=tablas, policy_document=politica_s3)

        # Week 20, activity 5 (ADR 0016): SIN_ENDPOINTS_DE_INTERFAZ=1 leaves the two interface endpoints out, for a batch
        # job's wait (0.02 USD per hour, and nothing inside the VPC runs then). The security groups and the key stay.
        interfaz = [] if sin_endpoints_de_interfaz() else [("Logs", "logs"), ("StepFunctions", "states")]
        for nombre, servicio in interfaz:
            ec2.CfnVPCEndpoint(
                self, f"Endpoint{nombre}", vpc_id=red.vpc_id, service_name=f"com.amazonaws.{region}.{servicio}",
                vpc_endpoint_type="Interface", subnet_ids=ids_una_az,
                security_group_ids=[sg_endpoints.security_group_id], private_dns_enabled=True,
                policy_document=politica_cuenta)

        suprimir_iam5(rol_flow, ["EscribirSoloEnSuGrupo", "DescribirGruposParaFlowLogs", "-"])


class Datos(Stack):
    """Activity 4, first slice: the lab's PostgreSQL in the base VPC. Single AZ, encrypted with the stack key,
    no public access, IAM authentication. The loader, the Knowledge Base and the agent role come in later slices."""

    def __init__(self, scope: Construct, id: str, red: ec2.Vpc, llave: kms.IKey, **kwargs):
        super().__init__(scope, id, **kwargs)

        sg_cargador = ec2.SecurityGroup(
            self, "SgCargador", vpc=red, allow_all_outbound=False,
            description="One-shot loader Lambda (activity 4): reaches PostgreSQL on 5432 only.")
        sg_bd = ec2.SecurityGroup(
            self, "SgBaseDeDatos", vpc=red, allow_all_outbound=False,
            description="PostgreSQL: 5432 only from the loader security group.")
        sg_bd.add_ingress_rule(sg_cargador, ec2.Port.tcp(5432), "PostgreSQL desde el cargador")
        sg_cargador.add_egress_rule(sg_bd, ec2.Port.tcp(5432), "PostgreSQL")
        # S3 is reached through the gateway endpoint, which routes by the managed prefix list (not by a public IP).
        # Without this egress rule the loader hangs on the first document upload. pl-63a5400a = com.amazonaws.us-east-1.s3.
        sg_cargador.add_egress_rule(ec2.Peer.prefix_list("pl-63a5400a"), ec2.Port.tcp(443), "HTTPS a S3 (endpoint gateway)")

        bd = rds.DatabaseInstance(
            self, "PostgreSQL",
            engine=rds.DatabaseInstanceEngine.postgres(version=rds.PostgresEngineVersion.of("16.15", "16")),  # 16.15: bare "16" is deprecated for new instances
            instance_type=ec2.InstanceType("t4g.micro"),
            vpc=red,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
            # Week 20, activity 9: the profile decides (spike/perfiles.json, ADR 0003): Single-AZ in one AZ in lab,
            # Multi-AZ in prod, where RDS picks the AZs (AvailabilityZone and MultiAZ do not go together).
            availability_zone=None if CFG["multi_az_bd"] else red.isolated_subnets[0].availability_zone,
            multi_az=CFG["multi_az_bd"],
            publicly_accessible=False,
            allocated_storage=20,
            storage_type=rds.StorageType.GP3,
            storage_encrypted=True,
            storage_encryption_key=llave,
            iam_authentication=True,
            credentials=rds.Credentials.from_generated_secret("admin_legado", encryption_key=llave),
            backup_retention=Duration.days(1),
            delete_automated_backups=True,
            deletion_protection=CFG["proteccion_borrado_bd"],
            auto_minor_version_upgrade=True,
            security_groups=[sg_bd],
            removal_policy=RemovalPolicy.DESTROY if CFG["politica_borrado"] == "DESTROY" else RemovalPolicy.RETAIN)

        self.bd = bd
        self.sg_cargador = sg_cargador
        self.sg_bd = sg_bd
        NagSuppressions.add_resource_suppressions(bd, [NagPackSuppression(
            id="AwsSolutions-RDS11", reason="PostgreSQL port 5432: the SG limits access to the loader Lambda.")])
        if not CFG["proteccion_borrado_bd"]:
            NagSuppressions.add_resource_suppressions(bd, [NagPackSuppression(
                id="AwsSolutions-RDS10", reason="Deletion protection is off in the lab only, so the teardown can delete the instance. Documented in the plan.")])
        if not CFG["multi_az_bd"]:
            NagSuppressions.add_resource_suppressions(bd, [NagPackSuppression(
                id="AwsSolutions-RDS3", reason="Single-AZ by lab design (plan, activity 4).")])
        NagSuppressions.add_resource_suppressions_by_path(self, "/semana19-datos/PostgreSQL/Secret/Resource", [NagPackSuppression(
            id="AwsSolutions-SMG4", reason="No automatic rotation in the lab: the rotation Lambda is outside activity 4; the password never leaves the secret encrypted with the stack's key.")])
        # Secrets Manager endpoint: the loader reads the master password from inside the VPC (no internet).
        sg_endpoint_secretos = ec2.SecurityGroup(
            self, "SgEndpointSecretos", vpc=red, allow_all_outbound=False,
            description="Interface endpoint de Secrets Manager: HTTPS solo desde el cargador.")
        sg_endpoint_secretos.add_ingress_rule(sg_cargador, ec2.Port.tcp(443), "HTTPS desde el cargador")
        sg_cargador.add_egress_rule(sg_endpoint_secretos, ec2.Port.tcp(443), "HTTPS al endpoint de Secrets Manager")
        politica_cuenta = {"Version": "2012-10-17", "Statement": [{
            "Sid": "SoloLaCuenta", "Effect": "Allow", "Principal": "*", "Action": "*", "Resource": "*",
            "Condition": {"StringEquals": {"aws:PrincipalAccount": Aws.ACCOUNT_ID}}}]}
        ec2.CfnVPCEndpoint(
            self, "EndpointSecretos", vpc_id=red.vpc_id, service_name=f"com.amazonaws.{self.region}.secretsmanager",
            # ADR 0006: 1 AZ in lab, 3 in prod, like base's endpoints (week 20, activity 9: it was in 1 AZ in both).
            vpc_endpoint_type="Interface", subnet_ids=[s.subnet_id for s in red.isolated_subnets[:CFG["azs"]]],
            security_group_ids=[sg_endpoint_secretos.security_group_id], private_dns_enabled=True,
            policy_document=politica_cuenta)

        # One-shot loader: seed 42, legado schema, copilot_ro and order_writer. Invoked by hand, once per session.
        # Week 20, activity 6 (H10): the loader writes to a project group on the key; before, the Lambda runtime created
        # /aws/lambda/<name> without it, and the boundary needed CreateLogGroup for that.
        grupo_cargador = logs.LogGroup(self, "LogsCargador", log_group_name=f"{PREFIJO_LOGS}datos/cargador",
                                       retention=logs.RetentionDays.ONE_WEEK, encryption_key=llave,
                                       removal_policy=RemovalPolicy.DESTROY)
        cargador = lambda_.Function(
            self, "Cargador", log_group=grupo_cargador, runtime=lambda_.Runtime.PYTHON_3_13, handler="handler.handler",
            # Sources only: every synth imports infra/loader/canarios.py (entorno_del_red_team), which leaves bytecode here.
            code=lambda_.Code.from_asset(str(Path(__file__).resolve().parents[1] / "loader"), exclude=["__pycache__"]),
            timeout=Duration.seconds(300), memory_size=512,
            vpc=red, vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
            security_groups=[sg_cargador], reserved_concurrent_executions=1,
            description="One-shot loader of the lab database (activity 4). Idempotent. Input: secret ARN and host.")
        saltar_checkov(cargador, {
            "CKV_AWS_116": "One-shot loader invoked by hand: the result comes back in the invocation response; there is no retry queue to watch."})
        # Identity policy: grant_read would also grant decrypt on the key, which lives in the base stack.
        cargador.add_to_role_policy(_declaracion(sid="LeerElSecretoDeLaBd", actions=["secretsmanager:GetSecretValue"],
                                                 resources=[bd.secret.secret_arn]))
        # Identity policy, not llave.grant_decrypt: the key lives in the base stack and its policy already delegates to IAM.
        cargador.add_to_role_policy(_declaracion(sid="DescifrarConLaLlaveDelProyecto", actions=["kms:Decrypt", "kms:DescribeKey"],
                                                 resources=[llave.key_arn]))
        # No bedrock-agent endpoint: its private DNS conflicts with the VPC (AWS rejected it). The KB ingestion job
        # is started from the operator terminal (control-plane call, not database access); see semana-19/actividad-4.md.

        # Knowledge Base: documents in an encrypted bucket, S3 Vectors as the store, Titan Text Embeddings V2.
        bucket_docs = s3.Bucket(
            self, "DocsKb", encryption=s3.BucketEncryption.KMS, encryption_key=llave, bucket_key_enabled=True,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL, enforce_ssl=True, versioned=True,
            removal_policy=RemovalPolicy.DESTROY, auto_delete_objects=False)
        # Week 20, activity 6 (H10): SSE-KMS with the project key, by full ARN (S3 Vectors takes no alias). It cannot be
        # changed after the bucket exists; the stack is created per session, so the next deploy creates it this way.
        vb = s3v.CfnVectorBucket(
            self, "VectoresKb", vector_bucket_name=f"semana19-kb-{Aws.ACCOUNT_ID}-{self.region}",
            encryption_configuration=s3v.CfnVectorBucket.EncryptionConfigurationProperty(
                sse_type="aws:kms", kms_key_arn=llave.key_arn))
        indice = s3v.CfnIndex(
            self, "IndiceKb", vector_bucket_arn=vb.attr_vector_bucket_arn, index_name="legado-kb",
            data_type="float32", dimension=1024, distance_metric="cosine")
        indice.add_dependency(vb)
        modelo_titan = f"arn:{Aws.PARTITION}:bedrock:{self.region}::foundation-model/amazon.titan-embed-text-v2:0"
        rol_kb = iam.Role(
            self, "RolKb", role_name=ROL_KB,
            assumed_by=iam.ServicePrincipal("bedrock.amazonaws.com", conditions={
                "StringEquals": {"aws:SourceAccount": Aws.ACCOUNT_ID}}),
            description="Knowledge Base role: reads the docs bucket and the vector index, embeds with Titan V2.")
        rol_kb.add_to_principal_policy(_declaracion(sid="LeerLosDocs", actions=["s3:GetObject", "s3:ListBucket"],
                                                    resources=[bucket_docs.bucket_arn, bucket_docs.arn_for_objects("docs/*")]))
        rol_kb.add_to_principal_policy(_declaracion(sid="UsarElIndice", actions=[
            "s3vectors:GetIndex", "s3vectors:PutVectors", "s3vectors:GetVectors", "s3vectors:DeleteVectors",
            "s3vectors:QueryVectors", "s3vectors:ListVectors"], resources=[indice.attr_index_arn]))
        rol_kb.add_to_principal_policy(_declaracion(sid="EmbeberConTitan", actions=["bedrock:InvokeModel"],
                                                    resources=[modelo_titan]))
        # Decrypt: the documents and the vectors (through S3 Vectors). GenerateDataKey: the vectors it writes and the
        # ingestion's transient data (week 20, activity 6, H10; bedrock/latest/userguide/encryption-kb.html).
        rol_kb.add_to_principal_policy(_declaracion(sid="UsarLaLlave", actions=[
            "kms:Decrypt", "kms:DescribeKey", "kms:GenerateDataKey"], resources=[llave.key_arn]))
        kb_lab = bedrock.CfnKnowledgeBase(
            self, "KbLegado", name="semana19-legado", role_arn=rol_kb.role_arn,
            knowledge_base_configuration=bedrock.CfnKnowledgeBase.KnowledgeBaseConfigurationProperty(
                type="VECTOR",
                vector_knowledge_base_configuration=bedrock.CfnKnowledgeBase.VectorKnowledgeBaseConfigurationProperty(
                    embedding_model_arn=modelo_titan,
                    embedding_model_configuration=bedrock.CfnKnowledgeBase.EmbeddingModelConfigurationProperty(
                        bedrock_embedding_model_configuration=bedrock.CfnKnowledgeBase.BedrockEmbeddingModelConfigurationProperty(
                            dimensions=1024, embedding_data_type="FLOAT32")))),
            storage_configuration=bedrock.CfnKnowledgeBase.StorageConfigurationProperty(
                type="S3_VECTORS",
                s3_vectors_configuration=bedrock.CfnKnowledgeBase.S3VectorsConfigurationProperty(
                    index_arn=indice.attr_index_arn)))
        kb_lab.node.add_dependency(rol_kb)
        fuente = bedrock.CfnDataSource(
            self, "FuenteDocsKb", knowledge_base_id=kb_lab.attr_knowledge_base_id, name="docs-legado",
            data_source_configuration=bedrock.CfnDataSource.DataSourceConfigurationProperty(
                type="S3", s3_configuration=bedrock.CfnDataSource.S3DataSourceConfigurationProperty(
                    bucket_arn=bucket_docs.bucket_arn, inclusion_prefixes=["docs/"])),
            server_side_encryption_configuration=bedrock.CfnDataSource.ServerSideEncryptionConfigurationProperty(
                kms_key_arn=llave.key_arn))
        fuente.add_dependency(kb_lab)
        cargador.add_to_role_policy(_declaracion(sid="EscribirDocsKb", actions=["s3:PutObject"],
                                                 resources=[bucket_docs.arn_for_objects("docs/*")]))
        cargador.add_to_role_policy(_declaracion(sid="IngestarKb", actions=["bedrock:StartIngestionJob"],
                                                 resources=[kb_lab.attr_knowledge_base_arn]))
        cargador.add_to_role_policy(_declaracion(sid="CifrarDocsKb", actions=["kms:GenerateDataKey", "kms:Encrypt"],
                                                 resources=[llave.key_arn]))
        NagSuppressions.add_resource_suppressions(bucket_docs, [NagPackSuppression(
            id="AwsSolutions-S1", reason="Access logs for the documents bucket off in the lab: the content is synthetic and the events are in CloudTrail.")])
        saltar_checkov(bucket_docs, {
            "CKV_AWS_18": "Access logs off in the lab (synthetic content; events in CloudTrail), same as AwsSolutions-S1."})
        suprimir_iam5(cargador, ["EscribirDocsKb"])
        suprimir_iam5(rol_kb, ["LeerLosDocs"])
        cdk.CfnOutput(self, "BucketDocsKb", value=bucket_docs.bucket_name)
        cdk.CfnOutput(self, "KbId", value=kb_lab.attr_knowledge_base_id)
        self.kb = kb_lab          # week 20, activity 6 (H2): the agent retrieves from it (stack computo)
        cdk.CfnOutput(self, "DataSourceId", value=fuente.attr_data_source_id)
        self.cargador = cargador
        cdk.CfnOutput(self, "ArnSecretoBd", value=bd.secret.secret_arn)
        cdk.CfnOutput(self, "HostBd", value=bd.db_instance_endpoint_address)
        cdk.CfnOutput(self, "NombreCargador", value=cargador.function_name)
        NagSuppressions.add_resource_suppressions(cargador.role, [NagPackSuppression(
            id="AwsSolutions-IAM4", reason="AWSLambdaVPCAccessExecutionRole: the loader needs to create network interfaces in the VPC; the AWS managed policy is the minimum for that.")],
            apply_to_children=True)
        NagSuppressions.add_resource_suppressions(cargador, [NagPackSuppression(
            id="AwsSolutions-L1", reason="Runtime Python 3.13, the latest approved for the lab; the loader is one-shot.")])

        saltar_checkov(bd, {
            "CKV_AWS_157": "Single-AZ by lab design (plan, activity 4); high availability is a production concern.",
            "CKV_AWS_118": "Enhanced monitoring off: it adds cost that the cost plan does not include; the lab uses the base metrics."})


@jsii.implements(IAspect)
class OmitirCheckovEnProveedorCdk:
    """CDK creates the custom resource provider of restrictDefaultSecurityGroup during synthesis: it is outside the
    VPC by design, runs once and has no DLQ. The skip carries that reason."""

    def visit(self, node):
        if getattr(node, "cfn_resource_type", None) == "AWS::Lambda::Function" and "VpcRestrictDefaultSGCustomResourceProvider" in node.node.path:
            saltar_checkov(node, {
                "CKV_AWS_117": "Custom resource that CDK generates to empty the default security group: it runs once when the VPC is created; outside the VPC by CDK's design.",
                "CKV_AWS_116": "CDK custom resource: a single invocation when the VPC is created; no dead-letter queue.",
                "CKV_AWS_115": "CDK custom resource: a single invocation; no concurrency limit.",
            })


def _definicion_guardrail() -> dict:
    """The Guardrail definition (semana-19/guardrail/definicion.py), loaded from its file."""
    ruta = Path(__file__).resolve().parents[2] / "guardrail" / "definicion.py"
    return cargar("definicion_guardrail", ruta).definicion_guardrail("semana19-legacybridge")


def _cargar_hoja(nombre: str):
    """A module under semana-19/ia (config and prompt texts), loaded by path like the definition of the guardrail."""
    ruta = Path(__file__).resolve().parents[2] / "ia" / nombre
    return cargar(f"ia_{ruta.stem}", ruta)


class Ia(Stack):
    """Activity 5: the Guardrail semana19-legacybridge and one published version, encrypted with the base key.

    CloudFormation's AWS::Bedrock::Guardrail has no tierConfig, so a custom resource (semana-19/guardrail/handler.py)
    creates the Guardrail with the definition of semana-19/guardrail/definicion.py: content filters and topics on the
    STANDARD tier (GuardrailChecks, cross-Region through the US guardrail profile), grounding on CLASSIC. The function
    has its own role (only Guardrail actions and the base key), outside the VPC, with its log group encrypted.
    """

    def __init__(self, scope: Construct, id: str, *, llave: kms.IKey, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)
        grupo = logs.LogGroup(
            self, "LogsCreadorGuardrail", log_group_name=f"{PREFIJO_LOGS}ia/creador-guardrail",
            retention=logs.RetentionDays.ONE_WEEK, encryption_key=llave, removal_policy=RemovalPolicy.DESTROY)
        creador = lambda_.Function(
            self, "CreadorGuardrail", runtime=lambda_.Runtime.PYTHON_3_13, handler="handler.handler",
            code=lambda_.Code.from_asset(str(Path(__file__).resolve().parents[2] / "guardrail"), exclude=[
                "comparar_determinista.py", "prueba_viva.py", "tests", "__pycache__", "resultados"]),
            timeout=Duration.minutes(2), memory_size=256, reserved_concurrent_executions=1, log_group=grupo,
            description="Creates the semana19-legacybridge guardrail with its tier (custom resource, activity 5).")
        saltar_checkov(creador, {
            "CKV_AWS_117": "Project custom resource: the Bedrock control plane API is public; outside the VPC by design.",
            "CKV_AWS_116": "Custom resource: CloudFormation retries and reports the failure in the response; there is no queue to watch.",
        })
        creador.add_to_role_policy(_declaracion(
            sid="GuardrailEnBedrock", actions=[
                "bedrock:CreateGuardrail", "bedrock:UpdateGuardrail", "bedrock:DeleteGuardrail",
                "bedrock:GetGuardrail", "bedrock:CreateGuardrailVersion", "bedrock:TagResource"],
            resources=[f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:guardrail/*"]))
        # CreateGuardrail with a cross-Region config is also authorized against the guardrail profile (account-scoped ARN).
        perfil = _definicion_guardrail()["crossRegionConfig"]["guardrailProfileIdentifier"]
        creador.add_to_role_policy(_declaracion(
            sid="PerfilEntreRegionesDelGuardrail", actions=["bedrock:CreateGuardrail", "bedrock:UpdateGuardrail"],
            resources=[f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:guardrail-profile/{perfil}"]))
        NagSuppressions.add_resource_suppressions(creador, [NagPackSuppression(
            id="AwsSolutions-L1", reason="Runtime Python 3.13, the latest approved for the lab; the custom resource runs once per deployment.")])
        NagSuppressions.add_resource_suppressions(creador.role, [NagPackSuppression(
            id="AwsSolutions-IAM4", reason="AWSLambdaBasicExecutionRole: write its logs to its own group; it is the minimum managed policy for a function outside the VPC.")], apply_to_children=True)
        NagSuppressions.add_resource_suppressions(creador.role, [NagPackSuppression(
            id="AwsSolutions-IAM5", reason="GuardrailEnBedrock: CreateGuardrail receives the guardrail's name, not its ARN; the ARN does not exist before it is created. Scoped to guardrail/* of this account and Region.")], apply_to_children=True)
        creador.add_to_role_policy(_declaracion(
            sid="LlaveDelGuardrail", actions=["kms:Decrypt", "kms:DescribeKey", "kms:GenerateDataKey", "kms:CreateGrant"],
            resources=[llave.key_arn]))
        recurso = cdk.CustomResource(
            self, "Guardrail", service_token=creador.function_arn,
            properties={**_definicion_guardrail(), "kmsKeyId": llave.key_arn})
        # Prompt Management: the agent's system prompt (ES and EN) with the model in one config value, encrypted with the
        # base key. Each change is a new version; the agent reads a pinned version (activity 6).
        modelo = _cargar_hoja("config.py").MODELO_ID
        textos = _cargar_hoja("prompts_sistema.py").PROMPTS
        for idioma, texto in textos.items():
            prompt = bedrock.CfnPrompt(
                self, f"Prompt{idioma.upper()}", name=f"semana19-sistema-{idioma}",
                description="System prompt of the LegacyBridge agent (activity 5).",
                customer_encryption_key_arn=llave.key_arn, default_variant="principal",  # gitleaks:allow -- a KMS key ARN attribute, not a key
                variants=[bedrock.CfnPrompt.PromptVariantProperty(
                    name="principal", template_type="TEXT", model_id=modelo,
                    template_configuration=bedrock.CfnPrompt.PromptTemplateConfigurationProperty(
                        text=bedrock.CfnPrompt.TextPromptTemplateConfigurationProperty(
                            text=texto, input_variables=[bedrock.CfnPrompt.PromptInputVariableProperty(name="nombre_empresa")])))])
            version = bedrock.CfnPromptVersion(self, f"VersionPrompt{idioma.upper()}", prompt_arn=prompt.attr_arn,
                                               description=f"Version pinned by the agent: system prompt {idioma}.")
            cdk.CfnOutput(self, f"ArnVersionPrompt{idioma.upper()}", value=version.attr_arn)
        self.guardrail_id = recurso.get_att_string("GuardrailId")
        self.guardrail_version = recurso.get_att_string("Version")
        cdk.CfnOutput(self, "IdGuardrail", value=recurso.get_att_string("GuardrailId"))
        cdk.CfnOutput(self, "VersionGuardrail", value=recurso.get_att_string("Version"))
        # Week 20, activity 2: one application inference profile per component, a copy of its system profile, tagged
        # componente with the component's name (over the stack's own componente=ia), so Cost Explorer splits by it.
        self.perfiles: dict[str, str] = {}
        for componente, origen in perfiles_de_aplicacion().items():
            perfil = bedrock.CfnApplicationInferenceProfile(
                self, f"Perfil{componente.capitalize()}", inference_profile_name=nombre_perfil_de_aplicacion(componente),
                description=f"Week 20: model cost of the {componente} component by tag",   # no commas: ^([0-9a-zA-Z:.][ _-]?)+$
                model_source=bedrock.CfnApplicationInferenceProfile.InferenceProfileModelSourceProperty(
                    copy_from=arn_perfil_de_sistema(origen)))
            Tags.of(perfil).add("componente", componente, priority=200)
            self.perfiles[componente] = perfil.attr_inference_profile_arn
            cdk.CfnOutput(self, f"ArnPerfil{componente.capitalize()}", value=perfil.attr_inference_profile_arn)
        # Week 20, activity 4 (ADR 0015 section 6): with RUTEO=r1, one more per new router candidate, a copy of its
        # system profile, tagged componente=agente: the router's calls are the agent's cost.
        for origen, nombre in perfiles_del_ruteo().items():
            perfil = bedrock.CfnApplicationInferenceProfile(
                self, f"Perfil{id_logico(nombre)}", inference_profile_name=nombre_perfil_de_aplicacion(nombre),
                description="Week 20 activity 4: a router candidate of the agente component",
                model_source=bedrock.CfnApplicationInferenceProfile.InferenceProfileModelSourceProperty(
                    copy_from=arn_perfil_de_sistema(origen)))
            Tags.of(perfil).add("componente", "agente", priority=200)
            self.perfiles[nombre] = perfil.attr_inference_profile_arn
            cdk.CfnOutput(self, f"ArnPerfil{id_logico(nombre)}", value=perfil.attr_inference_profile_arn)


class Computo(Stack):
    """Activity 6: the approval workflow (Step Functions `semana19-aprobacion`), the approver's HTTP API (`semana19-api`) and
    the Cognito pool `semana19-usuarios` (Essentials, ADR 0009) with its pre-token trigger. The task token lives in a
    DynamoDB table encrypted with the stack key, with a TTL (ADR 0011). Opt-in with COMPUTO=1, so the foundation
    snapshots do not change. Synthesis only: nothing here is deployed by this activity without authorization.

    The approved request is written by the order writer (order_writer, inside the VPC) after the approval. The agent's
    compute and the tools Lambda are not in this stack.
    """

    def __init__(self, scope: Construct, id: str, *, llave: kms.IKey, red: ec2.Vpc, bd: rds.DatabaseInstance,
                 sg_bd: ec2.SecurityGroup, sg_endpoints: ec2.SecurityGroup, guardrail_id: str, guardrail_version: str,
                 perfil_agente: str | None = None, perfiles_ruteo: dict[str, str] | None = None,
                 kb: bedrock.CfnKnowledgeBase | None = None, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)
        Aspects.of(self).add(VariablesConLaLlave(llave.key_arn))
        codigo = lambda_.Code.from_asset(str(Path(__file__).resolve().parents[2] / "computo"), exclude=["tests", "__pycache__"])

        def grupo(nombre: str) -> logs.LogGroup:
            return logs.LogGroup(self, f"Logs{nombre.replace('-', '')}", log_group_name=f"{PREFIJO_LOGS}computo/{nombre}",
                                 retention=logs.RetentionDays.ONE_WEEK, encryption_key=llave, removal_policy=RemovalPolicy.DESTROY)

        tabla = dynamodb.Table(
            self, "Tokens", partition_key=dynamodb.Attribute(name="id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST, encryption=dynamodb.TableEncryption.CUSTOMER_MANAGED,
            encryption_key=llave, time_to_live_attribute="expira", removal_policy=RemovalPolicy.DESTROY)

        pool = cognito.CfnUserPool(
            self, "Usuarios", user_pool_name="semana19-usuarios", user_pool_tier="ESSENTIALS",
            admin_create_user_config=cognito.CfnUserPool.AdminCreateUserConfigProperty(allow_admin_create_user_only=True),
            mfa_configuration="OFF",
            policies=cognito.CfnUserPool.PoliciesProperty(password_policy=cognito.CfnUserPool.PasswordPolicyProperty(
                minimum_length=12, require_lowercase=True, require_uppercase=True, require_numbers=True, require_symbols=True)))
        # Groups read by the pre-token trigger (computo/tokens.py); the test users are added to them by usuarios.py.
        # Separation of duties (Manuel's decision): compradores propose, the three approval groups decide up to their level.
        for id_grupo, nombre_grupo in (("GrupoAnalistas", "analistas"), ("GrupoCompradores", "compradores"),
                                       ("GrupoAprobadoresComprador", "aprobadores-comprador"),
                                       ("GrupoAprobadoresGerente", "aprobadores-gerente"),
                                       ("GrupoAprobadoresDirector", "aprobadores-director")):
            cognito.CfnUserPoolGroup(self, id_grupo, user_pool_id=pool.ref, group_name=nombre_grupo,
                                     description=f"Grupo {nombre_grupo} de LegacyBridge (activity 6)")
        servidor = cognito.CfnUserPoolResourceServer(
            self, "ServidorLegacyBridge", user_pool_id=pool.ref, identifier="legacybridge", name="LegacyBridge",
            scopes=[cognito.CfnUserPoolResourceServer.ResourceServerScopeTypeProperty(
                        scope_name="consultas", scope_description="Consultas del agente"),
                    cognito.CfnUserPoolResourceServer.ResourceServerScopeTypeProperty(
                        scope_name="aprobaciones", scope_description="Aprobaciones de órdenes")])
        servidor_legado = cognito.CfnUserPoolResourceServer(
            self, "ServidorLegado", user_pool_id=pool.ref, identifier="legado", name="Legado datos",
            scopes=[cognito.CfnUserPoolResourceServer.ResourceServerScopeTypeProperty(scope_name=nombre, scope_description=descripcion)
                    for nombre, descripcion in (("leer", "Lectura del esquema legado"), ("proveedores", "Proveedores"),
                                                ("ventas", "Ventas"), ("compras_proponer", "Proponer órdenes de compra"))])
        cliente = cognito.CfnUserPoolClient(
            self, "ClienteApp", user_pool_id=pool.ref, client_name="semana19-app", generate_secret=False,
            allowed_o_auth_flows=["code"], allowed_o_auth_flows_user_pool_client=True,
            allowed_o_auth_scopes=["openid", "email", "profile", "legacybridge/consultas", "legacybridge/aprobaciones",
                                   "legado/leer", "legado/proveedores", "legado/ventas", "legado/compras_proponer"],
            callback_ur_ls=["http://localhost:8080/callback"],  # GAP: managed login steps not verified (ADR 0010)
            supported_identity_providers=["COGNITO"], prevent_user_existence_errors="ENABLED",
            # Lab tests (activity 6): admin password login from the terminal, for the two test users only. Revert by removing it.
            explicit_auth_flows=["ALLOW_ADMIN_USER_PASSWORD_AUTH", "ALLOW_REFRESH_TOKEN_AUTH"])
        cliente.node.add_dependency(servidor)
        cliente.node.add_dependency(servidor_legado)

        token_fn = lambda_.Function(
            self, "FuncionTokens", runtime=lambda_.Runtime.PYTHON_3_13, handler="tokens.handler", code=codigo,
            timeout=Duration.seconds(5), memory_size=128, log_group=grupo("tokens"), reserved_concurrent_executions=2,
            description="Pre-token generation V2: adds the LegacyBridge scopes from the groups (ADR 0009).")
        token_fn.add_permission("PermisoCognito", principal=iam.ServicePrincipal("cognito-idp.amazonaws.com"),
                                source_arn=pool.attr_arn)
        pool.lambda_config = cognito.CfnUserPool.LambdaConfigProperty(
            pre_token_generation_config=cognito.CfnUserPool.PreTokenGenerationConfigProperty(
                lambda_arn=token_fn.function_arn, lambda_version="V2_0"))

        registrar = lambda_.Function(
            self, "FuncionRegistrarToken", runtime=lambda_.Runtime.PYTHON_3_13, handler="aprobacion.handler_registrar",
            code=codigo, timeout=Duration.seconds(10), memory_size=128, log_group=grupo("registrar-token"),
            reserved_concurrent_executions=2,
            environment={"TABLA_TOKENS": tabla.table_name},
            description="Stores the approval task token in DynamoDB (activity 6). The token is never logged.")
        # Only what the handler does: put_item of the token row (no batch writes, no describe, no re-encrypt).
        tabla.grant(registrar, "dynamodb:PutItem")
        # DynamoDB calls kms:Decrypt on the table key for any item write too (live: PutItem denied without it).
        llave.grant(registrar.role, "kms:Decrypt", "kms:Encrypt", "kms:GenerateDataKey", "kms:DescribeKey")

        # Order writer (activity 6): the only step that writes purchase_orders, as order_writer, inside the VPC.
        sg_escritor = ec2.SecurityGroup(
            self, "SgEscritor", vpc=red, allow_all_outbound=False,
            description="Order writer Lambda (activity 6): PostgreSQL 5432 and HTTPS to the endpoints only.")
        sg_escritor.add_egress_rule(ec2.Peer.security_group_id(sg_bd.security_group_id), ec2.Port.tcp(5432), "PostgreSQL")
        sg_escritor.add_egress_rule(ec2.Peer.security_group_id(sg_endpoints.security_group_id), ec2.Port.tcp(443),
                                    "HTTPS a los endpoints (logs)")
        ec2.CfnSecurityGroupIngress(
            self, "BdDesdeEscritor", group_id=sg_bd.security_group_id, ip_protocol="tcp", from_port=5432, to_port=5432,
            source_security_group_id=sg_escritor.security_group_id, description="PostgreSQL desde el escritor de ordenes")
        ec2.CfnSecurityGroupIngress(
            self, "EndpointsDesdeEscritor", group_id=sg_endpoints.security_group_id, ip_protocol="tcp", from_port=443,
            to_port=443, source_security_group_id=sg_escritor.security_group_id, description="HTTPS desde el escritor")
        codigo_escritor = lambda_.Code.from_asset(str(Path(__file__).resolve().parents[2]), exclude=[
            "infra/cdk", "cdk.out", "**/cdk.out", "tests", "**/tests", "**/__pycache__", "**/*.gz", "resultados", "video", "**/.secretos.env",
            ".venv", "**/.venv", ".build",  # .build holds the agent package (its own asset)
            # Activity 8: the IaC spike is not the writer's code, and a local `terraform init` leaves 729 MB of providers
            # in spike/terraform/.terraform (ignored by git), which took the asset over Lambda's 250 MB unzipped limit.
            "spike", "**/.terraform", "eval", "arquitectura"])
        escritor = lambda_.Function(
            self, "FuncionEscritor", runtime=lambda_.Runtime.PYTHON_3_13, handler="computo.escritor.handler_escritor",
            code=codigo_escritor, timeout=Duration.seconds(30), memory_size=256, log_group=grupo("escritor"),
            reserved_concurrent_executions=2,
            vpc=red, vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
            security_groups=[sg_escritor], environment={"HOST_BD": bd.db_instance_endpoint_address},
            description="Order writer (activity 6): writes the pending order and then the decision, as order_writer.")
        # The token's function refuses an order without its proposal, so the writer that sends it is updated first (week 26).
        registrar.node.add_dependency(escritor)
        escritor.add_to_role_policy(_declaracion(
            sid="ConectarComoOrderWriter", actions=["rds-db:connect"],
            resources=[f"arn:{Aws.PARTITION}:rds-db:{REGION}:{Aws.ACCOUNT_ID}:dbuser:{bd.instance_resource_id}/order_writer"]))
        NagSuppressions.add_resource_suppressions(escritor.role, [NagPackSuppression(
            id="AwsSolutions-IAM4", reason="AWSLambdaVPCAccessExecutionRole: create and delete the Lambda's network interface in its subnet and write its logs; the minimum managed policy for a function inside a VPC.")])
        NagSuppressions.add_resource_suppressions(escritor, [NagPackSuppression(
            id="AwsSolutions-L1", reason="Runtime Python 3.13, the latest approved for the lab (same as the rest of the stack's functions).")])

        # Tools Lambda (activity 6b): read-only SQL as copilot_ro and the approval starter. Same VPC rules as the writer:
        # PostgreSQL to the database and HTTPS to the endpoints only. It is not invoked by any route in this change.
        sg_herramientas = ec2.SecurityGroup(
            self, "SgHerramientas", vpc=red, allow_all_outbound=False,
            description="Tools Lambda (activity 6b): PostgreSQL 5432 and HTTPS to the endpoints only.")
        sg_herramientas.add_egress_rule(ec2.Peer.security_group_id(sg_bd.security_group_id), ec2.Port.tcp(5432), "PostgreSQL")
        sg_herramientas.add_egress_rule(ec2.Peer.security_group_id(sg_endpoints.security_group_id), ec2.Port.tcp(443),
                                        "HTTPS a los endpoints (Step Functions, logs)")
        ec2.CfnSecurityGroupIngress(
            self, "BdDesdeHerramientas", group_id=sg_bd.security_group_id, ip_protocol="tcp", from_port=5432, to_port=5432,
            source_security_group_id=sg_herramientas.security_group_id, description="PostgreSQL desde la funcion de herramientas")
        ec2.CfnSecurityGroupIngress(
            self, "EndpointsDesdeHerramientas", group_id=sg_endpoints.security_group_id, ip_protocol="tcp", from_port=443,
            to_port=443, source_security_group_id=sg_herramientas.security_group_id, description="HTTPS desde la funcion de herramientas")
        # The tools run from the agent package (infra/paquete_agente.py): it carries the week 16 read-only guard
        # (semana-16/legacy-schema-audit), sqlglot, pg8000 and the RDS bundle at the paths the code computes.
        ruta_agente = Path(__file__).resolve().parents[2] / ".build" / "agente"
        if not (ruta_agente / "pydantic").is_dir() and os.environ.get("S19_SIN_DEPENDENCIAS") != "1":
            raise RuntimeError("the agent package is missing: run python3 semana-19/infra/paquete_agente.py before deploying")
        herramientas = lambda_.Function(
            self, "FuncionHerramientas", runtime=lambda_.Runtime.PYTHON_3_13, handler="app.herramientas.construccion.handler_lambda",
            code=lambda_.Code.from_asset(str(ruta_agente)), timeout=Duration.seconds(30), memory_size=256, log_group=grupo("herramientas"),
            vpc=red, vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
            security_groups=[sg_herramientas], reserved_concurrent_executions=2,
            environment={"HOST_BD": bd.db_instance_endpoint_address, **entorno_del_red_team()},
            description="Tools (activity 6b): read-only SQL as copilot_ro and the start of the approval workflow.")
        herramientas.add_to_role_policy(_declaracion(
            sid="ConectarComoCopilotRo", actions=["rds-db:connect"],
            resources=[f"arn:{Aws.PARTITION}:rds-db:{REGION}:{Aws.ACCOUNT_ID}:dbuser:{bd.instance_resource_id}/copilot_ro"]))
        NagSuppressions.add_resource_suppressions(herramientas.role, [NagPackSuppression(
            id="AwsSolutions-IAM4", reason="AWSLambdaVPCAccessExecutionRole: create and delete the Lambda's network interface in its subnet and write its logs; the minimum managed policy for a function inside the VPC.")])
        NagSuppressions.add_resource_suppressions(herramientas, [NagPackSuppression(
            id="AwsSolutions-L1", reason="Runtime Python 3.13, the latest approved for the lab (same as the rest of the stack's functions).")])
        suprimir_iam5(herramientas.role, trazar(herramientas))

        # Agent (activity 6b): the week 13 loop with the guardrail, the budget and the spans of week 17. Outside the VPC:
        # it calls Bedrock and the tools function through their public endpoints. Not behind any route yet.
        grupo_spans = grupo("spans")
        # Questions and answers (activity 6b): encrypted with the stack key, owner as a hash, expired by TTL after 7 days.
        tabla_consultas = dynamodb.Table(
            self, "Consultas", partition_key=dynamodb.Attribute(name="id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST, encryption=dynamodb.TableEncryption.CUSTOMER_MANAGED,
            encryption_key=llave, time_to_live_attribute="expira", removal_policy=RemovalPolicy.DESTROY)
        NagSuppressions.add_resource_suppressions(tabla_consultas, [NagPackSuppression(
            id="AwsSolutions-DDB3", reason="Queries: ephemeral answers with a 7-day TTL; point-in-time recovery adds nothing here and its cost is not verified.")])
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from ia.config import MODELO_ID as modelo_con_perfil  # the one place the model id lives (ia/config.py)
        perfil_modelo = modelo_con_perfil                       # us.<family>...
        # Week 20, activity 6 (H4, ADR 0018): the agent's on-failure destination marks the question 'error' with its
        # reason. A Lambda, not a queue: the record carries the user's token and question, and nothing stores them.
        fallo = lambda_.Function(
            self, "FuncionFalloAgente", runtime=lambda_.Runtime.PYTHON_3_13, handler="app.consultas.fallo.handler_lambda",
            code=lambda_.Code.from_asset(str(ruta_agente)), timeout=Duration.seconds(10), memory_size=128,
            log_group=grupo("fallo-agente"), reserved_concurrent_executions=1,
            environment={"TABLA_CONSULTAS": tabla_consultas.table_name},
            description="On-failure destination of the agent (week 20, activity 6): marks the question error, with its reason.")
        fallo.add_to_role_policy(_declaracion(
            sid="MarcarConsultaFallida", actions=["dynamodb:UpdateItem"], resources=[tabla_consultas.table_arn]))
        llave.grant(fallo.role, "kms:Decrypt", "kms:Encrypt", "kms:GenerateDataKey", "kms:DescribeKey")
        NagSuppressions.add_resource_suppressions(fallo.role, [NagPackSuppression(
            id="AwsSolutions-IAM4", reason="AWSLambdaBasicExecutionRole: write its logs to its own group; the function is outside the VPC.")])
        NagSuppressions.add_resource_suppressions(fallo, [NagPackSuppression(
            id="AwsSolutions-L1", reason="Runtime Python 3.13, the latest approved for the lab (same as the rest of the stack's functions).")])
        timeout_agente = CAP["parametros"]["timeout_agente_s"]
        agente = lambda_.Function(
            self, "FuncionAgente", runtime=lambda_.Runtime.PYTHON_3_13, handler="app.consultas.worker.handler_lambda",
            code=lambda_.Code.from_asset(str(ruta_agente)), timeout=Duration.seconds(timeout_agente), memory_size=512,
            log_group=grupo("agente"), reserved_concurrent_executions=CAP["concurrencia"]["agente"],
            # Activity 9: POST /consultas invokes it asynchronously. The worker catches every exception, but a timeout
            # or a crash would be retried twice by Lambda, each retry a new paid run of the model. No retries.
            retry_attempts=0,
            # Week 20, activity 6 (ADR 0017): a throttled event waits at most this long (the default is 6 hours), then
            # goes to the on-failure destination, like a timeout or a crash (ADR 0018).
            max_event_age=Duration.seconds(CAP["edad_maxima_evento_s"]),
            on_failure=destinos.LambdaDestination(fallo, response_only=False),
            environment={"FUNCION_HERRAMIENTAS": herramientas.function_name, "GUARDRAIL_ID": guardrail_id,
                         "GUARDRAIL_VERSION": guardrail_version, "GRUPO_SPANS": grupo_spans.log_group_name,
                         "S19_RUTA_SEMANA13": "/var/task/semana-13", "TABLA_CONSULTAS": tabla_consultas.table_name,
                         "MODELO": perfil_agente or perfil_modelo,
                         **entorno_del_camino(), **entorno_del_presupuesto(), **entorno_de_la_cache(),
                         **entorno_del_ruteo(perfiles_ruteo), **entorno_del_plazo(), **entorno_de_falla_forzada(),
                         **entorno_de_trazas(), **entorno_del_red_team()},
            description="Agent (activity 6b): answers a question with the week 13 loop, the guardrail and the budget.")
        # Week 20, activity 2: with the application profile, the role names that profile in place of the system one;
        # the foundation model behind it stays the only model (inference-profiles-prereq: the profile and the
        # foundation model in each Region it routes to). Any other model or profile is still denied.
        # Week 20, activity 4 (ADR 0015 section 6): with RUTEO=r1 the same statement names each router candidate,
        # cheapest first: its profile, then its foundation model in any Region. Nothing else.
        llamadas = {perfil_modelo: perfil_agente} if not perfiles_ruteo else perfiles_ruteo
        agente.add_to_role_policy(_declaracion(
            sid="ModeloDeHaikuPorConverse", actions=["bedrock:InvokeModel"],
            resources=[*[arn or arn_perfil_de_sistema(m) for m, arn in llamadas.items()],   # None: the system one
                       *[f"arn:{Aws.PARTITION}:bedrock:*::foundation-model/{m.split('.', 1)[1]}" for m in llamadas]]))
        # The guardrail uses the cross-Region profile us.guardrail.v1:0: ApplyGuardrail needs the guardrail and the
        # profile in each destination Region (Bedrock guide, guardrail profile permissions).
        agente.add_to_role_policy(_declaracion(
            sid="GuardrailDelAgente", actions=["bedrock:ApplyGuardrail"],
            resources=[f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:guardrail/{guardrail_id}",
                       *arns_perfil_guardrail()]))
        if kb is not None:
            # Week 20, activity 6 (H2, ADR 0008): Retrieve on this stack's Knowledge Base only.
            agente.add_to_role_policy(_declaracion(
                sid="RecuperarDeLaKb", actions=["bedrock:Retrieve"], resources=[kb.attr_knowledge_base_arn]))
            agente.add_environment("KB_ID", kb.attr_knowledge_base_id)
            agente.add_environment("KB_RESULTADOS", str(CFG["kb"]["resultados"]))
        agente.add_to_role_policy(_declaracion(
            sid="EscribirSpansDelAgente", actions=["logs:CreateLogStream", "logs:PutLogEvents"],
            resources=[grupo_spans.log_group_arn, f"{grupo_spans.log_group_arn}:*"]))
        agente.add_to_role_policy(iam.PolicyStatement(
            sid="InvocarHerramientas", actions=["lambda:InvokeFunction"], resources=[herramientas.function_arn]))
        agente.add_to_role_policy(_declaracion(
            sid="ActualizarConsultas", actions=["dynamodb:UpdateItem"], resources=[tabla_consultas.table_arn]))
        llave.grant(agente.role, "kms:Decrypt", "kms:GenerateDataKey", "kms:DescribeKey")
        NagSuppressions.add_resource_suppressions(agente.role, [NagPackSuppression(
            id="AwsSolutions-IAM4", reason="AWSLambdaBasicExecutionRole: write its logs to its own group; the function is outside the VPC.")])
        NagSuppressions.add_resource_suppressions(agente, [NagPackSuppression(
            id="AwsSolutions-L1", reason="Runtime Python 3.13, the latest approved for the lab (same as the rest of the stack's functions).")])
        suprimir_iam5(agente.role, ["ModeloDeHaikuPorConverse", "EscribirSpansDelAgente", *trazar(agente, otlp=True)])

        # The workflow (spec: "writes the PENDING_APPROVAL request; waits for the task token"): the writer inserts the
        # pending order, the token is stored with the order's required level and requester, and after the approver's
        # decision the writer records it (APPROVED or REJECTED). Both writes run as order_writer.
        proponer = tasks.LambdaInvoke(
            self, "EscribirPropuesta", lambda_function=escritor,
            payload=sfn.TaskInput.from_object({"operacion": "proponer", "solicitud.$": "$.solicitud"}),
            payload_response_only=True, result_path="$.orden")
        espera = tasks.LambdaInvoke(
            self, "RegistrarToken", lambda_function=registrar,
            integration_pattern=sfn.IntegrationPattern.WAIT_FOR_TASK_TOKEN,
            payload=sfn.TaskInput.from_object({"id.$": "$.id", "token": sfn.JsonPath.task_token,
                                               "orden.$": "$.orden", "solicitud.$": "$.solicitud"}),
            result_path="$.decision", timeout=Duration.seconds(espera_de_aprobacion()))
        decidir = tasks.LambdaInvoke(
            self, "EscribirDecision", lambda_function=escritor,
            payload=sfn.TaskInput.from_object({"operacion": "decidir", "po_id.$": "$.orden.po_id",
                                               "decision.$": "$.decision"}),
            payload_response_only=True, result_path="$.resultado")

        # Week 20, activity 6 (H10): executions encrypted with the project key. The role has a name so the boundary can
        # let it call KMS without kms:ViaService (KmsDirectoDelLimite); CDK grants it Decrypt and GenerateDataKey with
        # the state machine's ARN as encryption context. StartExecution and SendTaskSuccess need no key permission
        # (step-functions/latest/dg/encryption-at-rest.html, read 2026-12-02).
        rol_maquina = iam.Role(
            self, "RolAprobacion", role_name=ROL_MAQUINA_APROBACION,
            assumed_by=iam.ServicePrincipal("states.amazonaws.com", conditions={
                "StringEquals": {"aws:SourceAccount": Aws.ACCOUNT_ID}}),
            description="Approval state machine: invokes its functions, writes its logs, encrypts its executions.")
        maquina = sfn.StateMachine(
            self, "Aprobacion", state_machine_name="semana19-aprobacion", role=rol_maquina,
            encryption_configuration=sfn.CustomerManagedEncryptionConfiguration(llave),
            definition_body=sfn.DefinitionBody.from_chainable(proponer.next(espera).next(decidir)),
            logs=sfn.LogOptions(destination=grupo("aprobacion"), level=sfn.LogLevel.ALL, include_execution_data=False),
            tracing_enabled=True, timeout=Duration.hours(24))
        retirar_permiso_amplio_de_entrega_de_logs(llave)

        aprobar = lambda_.Function(
            self, "FuncionAprobar", runtime=lambda_.Runtime.PYTHON_3_13, handler="aprobacion.handler_aprobar", code=codigo,
            timeout=Duration.seconds(10), memory_size=128, log_group=grupo("aprobar"), reserved_concurrent_executions=2,
            environment={"TABLA_TOKENS": tabla.table_name},
            description="Approver's decision: sends success or failure to the approval state machine (activity 6).")
        # Only what the handler does: get_item to read the token, delete_item after the decision (no scan, query or stream).
        tabla.grant(aprobar, "dynamodb:GetItem", "dynamodb:DeleteItem")
        llave.grant(aprobar.role, "kms:Decrypt", "kms:DescribeKey")
        # SendTaskSuccess takes no resource type (Service Authorization Reference): AWS evaluates it against '*', so a
        # state machine ARN here never matches. The task token itself names the execution. Approval and rejection both
        # go as SendTaskSuccess (the workflow's next state writes the decision), so SendTaskFailure is not granted.
        aprobar.add_to_role_policy(iam.PolicyStatement(
            sid="DecisionAlFlujo", actions=["states:SendTaskSuccess"], resources=["*"]))

        autorizador = apigwv2_auth.HttpJwtAuthorizer(
            "AutorizadorJwt", jwt_issuer=f"https://cognito-idp.{REGION}.amazonaws.com/{pool.ref}",
            jwt_audience=[cliente.ref], identity_source=["$request.header.Authorization"])
        api = apigwv2.HttpApi(self, "Api", api_name="semana19-api", create_default_stage=True)
        api.add_routes(
            path="/aprobaciones/{id}", methods=[apigwv2.HttpMethod.POST, apigwv2.HttpMethod.GET],   # decide, and see it first
            integration=apigwv2_int.HttpLambdaIntegration("IntegracionAprobar", aprobar), authorizer=autorizador)
        etapa = api.default_stage.node.default_child
        etapa.access_log_settings = apigwv2.CfnStage.AccessLogSettingsProperty(
            destination_arn=grupo("api-acceso").log_group_arn,
            format=json.dumps({"requestId": "$context.requestId", "routeKey": "$context.routeKey",
                               "status": "$context.status", "responseLatency": "$context.responseLatency"}))
        for hijo in api.node.find_all():
            if isinstance(hijo, apigwv2.CfnRoute) and hijo.route_key.endswith(" /aprobaciones/{id}"):
                hijo.authorization_scopes = ["legacybridge/aprobaciones"]

        NagSuppressions.add_resource_suppressions(tabla, [NagPackSuppression(
            id="AwsSolutions-DDB3", reason="Task tokens: they expire by TTL after 24 h and are deleted when the decision is made; point-in-time recovery adds nothing here and its cost is not verified.")])
        NagSuppressions.add_resource_suppressions(pool, [
            NagPackSuppression(id="AwsSolutions-COG2", reason="MFA off in the lab: test users created by an administrator (ADR 0013); the MFA decision belongs to activity 8."),
            NagPackSuppression(id="AwsSolutions-COG8", reason="Essentials feature plan per ADR 0009 (cost authorized by Manuel); Plus is not authorized and its cost is not verified.")])
        for funcion in (token_fn, registrar, aprobar):
            NagSuppressions.add_resource_suppressions(funcion, [NagPackSuppression(
                id="AwsSolutions-L1", reason="Runtime Python 3.13, the latest approved for the lab (same as the guardrail creator).")])
            NagSuppressions.add_resource_suppressions(funcion.role, [NagPackSuppression(
                id="AwsSolutions-IAM4", reason="AWSLambdaBasicExecutionRole: write its logs to its own group, the minimum managed policy for a function outside the VPC.")])
        NagSuppressions.add_resource_suppressions(aprobar.role, [NagPackSuppression(
            id="AwsSolutions-IAM5", reason="Read and delete on the tokens table (and its indexes). | DecisionAlFlujo: " + EXCEPCIONES["DecisionAlFlujo"])], apply_to_children=True)
        NagSuppressions.add_resource_suppressions(maquina.role, [NagPackSuppression(
            id="AwsSolutions-IAM5", reason="Step Functions requires logs:*Log* on '*' to deliver its logs (it does not accept a narrower resource); the invocation of the logging Lambda is scoped to its ARN.")], apply_to_children=True)
        # Week 19 (#227) granted this role the key's encrypt and decrypt actions with no condition, for its encrypted log
        # group; the boundary then narrowed them to DynamoDB, S3 and Secrets Manager. Week 20, activity 6 (H10): the
        # executions are on the key, CDK grants the two context-bound statements the Step Functions guide asks for, and
        # KmsDirectoDelLimite would no longer narrow an unconditioned grant, so there is none. The logs statement's
        # context is an ARN pattern: ArnLike, not StringEquals (ValidatePolicy WILDCARD_WITHOUT_LIKE_OPERATOR).
        contexto_de_logs_con_arn_like(rol_maquina)
        herramientas.add_to_role_policy(iam.PolicyStatement(
            sid="ArrancarAprobacion", actions=["states:StartExecution"], resources=[maquina.state_machine_arn]))
        herramientas.add_environment("ARN_APROBACION", maquina.state_machine_arn)  # herramientas/construccion.REQUERIDAS

        # Questions (activity 6b): POST /consultas starts the agent asynchronously; GET /consultas/{id} reads the owner's answer.
        consultas_api = lambda_.Function(
            self, "FuncionConsultas", runtime=lambda_.Runtime.PYTHON_3_13, handler="app.consultas.api.handler_lambda",
            code=lambda_.Code.from_asset(str(ruta_agente)), timeout=Duration.seconds(10), memory_size=128,
            log_group=grupo("consultas"), reserved_concurrent_executions=CAP["concurrencia"]["consultas"],
            environment={"TABLA_CONSULTAS": tabla_consultas.table_name, "FUNCION_AGENTE": agente.function_name,
                         "VENCIMIENTO_EN_CURSO_S": str(CAP["vencimiento_en_curso_s"])},
            description="HTTP handler for POST /consultas and GET /consultas/{id} (activity 6b).")
        consultas_api.add_to_role_policy(_declaracion(
            sid="LeerEscribirConsultas", actions=["dynamodb:PutItem", "dynamodb:GetItem", "dynamodb:UpdateItem"],
            resources=[tabla_consultas.table_arn]))
        llave.grant(consultas_api.role, "kms:Decrypt", "kms:Encrypt", "kms:GenerateDataKey", "kms:DescribeKey")
        consultas_api.add_to_role_policy(iam.PolicyStatement(
            sid="IniciarAgente", actions=["lambda:InvokeFunction"], resources=[agente.function_arn]))
        ruta_consulta = apigwv2_int.HttpLambdaIntegration("IntegracionConsultaCrear", consultas_api)
        ruta_lectura = apigwv2_int.HttpLambdaIntegration("IntegracionConsultaLeer", consultas_api)
        api.add_routes(path="/consultas", methods=[apigwv2.HttpMethod.POST], integration=ruta_consulta, authorizer=autorizador)
        api.add_routes(path="/consultas/{id}", methods=[apigwv2.HttpMethod.GET], integration=ruta_lectura, authorizer=autorizador)
        for hijo in api.node.find_all():
            if isinstance(hijo, apigwv2.CfnRoute) and hijo.route_key in ("POST /consultas", "GET /consultas/{id}"):
                hijo.authorization_scopes = ["legacybridge/consultas"]
        limitar_etapa(etapa, api)
        NagSuppressions.add_resource_suppressions(consultas_api.role, [NagPackSuppression(
            id="AwsSolutions-IAM4", reason="AWSLambdaBasicExecutionRole: write its logs to its own group; the function is outside the VPC.")])
        NagSuppressions.add_resource_suppressions(consultas_api, [NagPackSuppression(
            id="AwsSolutions-L1", reason="Runtime Python 3.13, the latest approved for the lab (same as the rest of the stack's functions).")])
        suprimir_iam5(consultas_api.role, trazar(consultas_api))

        # Activity 9: the checkov findings of this stack that stay, each with its reason (the fixes are above:
        # reserved concurrency on every function and no async retries for the agent).
        sin_secretos = ("CKV_AWS_173", "The environment holds resource names, IDs and the database host only: no "
                        "secret (the database uses IAM authentication; its secret stays in Secrets Manager). Lambda "
                        "encrypts it at rest with its AWS managed key.")
        sincronas = {token_fn: "Cognito calls the pre-token trigger synchronously",
                     registrar: "Step Functions invokes it synchronously (LambdaInvoke, RequestResponse)",
                     escritor: "Step Functions invokes it synchronously (LambdaInvoke, RequestResponse)",
                     herramientas: "the agent and the gateway invoke it synchronously (RequestResponse)",
                     aprobar: "the HTTP API invokes it synchronously",
                     consultas_api: "the HTTP API invokes it synchronously"}
        for funcion, quien in sincronas.items():
            omisiones = {"CKV_AWS_116": f"{quien}: a dead-letter queue applies only to asynchronous invocations."}
            if funcion is not token_fn:
                omisiones[sin_secretos[0]] = sin_secretos[1]
            saltar_checkov(funcion, omisiones)
        saltar_checkov(agente, {
            "CKV_AWS_116": "Invoked asynchronously by POST /consultas, with retry_attempts=0 and a maximum event age of "
                           "60 s. Its failures go to an on-failure destination (FuncionFalloAgente, ADR 0018), not to a "
                           "dead-letter queue: the failed event carries the user's token, and a queue would store it.",
            sin_secretos[0]: sin_secretos[1]})
        saltar_checkov(fallo, {
            "CKV_AWS_116": "Lambda invokes it as the agent's on-failure destination; a dead-letter queue of the "
                           "destination would store the failed event, which carries the user's token (ADR 0018).",
            sin_secretos[0]: sin_secretos[1]})
        for funcion in (token_fn, registrar, aprobar, consultas_api, agente, fallo):
            saltar_checkov(funcion, {
                "CKV_AWS_117": "Outside the VPC by design (ADR 0004): it reaches only public AWS APIs (Cognito, DynamoDB, "
                               "Step Functions, Lambda, Bedrock) and no resource inside the VPC; inside the isolated "
                               "subnets it would need more interface endpoints than ADR 0005 provides."})
        saltar_checkov(tabla, {"CKV_AWS_28": "Task tokens expire by TTL after 24 h and are deleted on the decision: a "
                                             "point-in-time restore would bring back expired tokens (ADR 0011)."})
        saltar_checkov(tabla_consultas, {"CKV_AWS_28": "Ephemeral answers with a 7-day TTL; nothing to restore."})

        cdk.CfnOutput(self, "IdUsuarios", value=pool.ref)
        cdk.CfnOutput(self, "IdClienteApp", value=cliente.ref)
        cdk.CfnOutput(self, "UrlApi", value=api.api_endpoint)
        cdk.CfnOutput(self, "ArnAprobacion", value=maquina.state_machine_arn)
        cdk.CfnOutput(self, "ArnAgente", value=agente.function_arn)
        # What the gateway stack (activity 7) needs: its target and its inbound authorizer.
        self.herramientas, self.id_usuarios, self.id_cliente = herramientas, pool.ref, cliente.ref


GRUPO_PRONOSTICO = f"{PREFIJO_LOGS}control/pronostico"
FUNCION_PRONOSTICO = "semana19-pronostico-presupuesto"


def funcion_del_pronostico(pila: Stack, llave: kms.Key) -> lambda_.Function:
    """Week 20, activity 9 (option c, Manuel's choice of 2026-12-08): the function behind the dashboard's budget
    forecast widget. Inline code (the control stack has no assets), its own log group on the alerts key, and a role
    that may only read the budget semana19 and write to that group."""
    cuenta = Aws.ACCOUNT_ID
    grupo_arn = f"arn:{Aws.PARTITION}:logs:{REGION}:{cuenta}:log-group:{GRUPO_PRONOSTICO}"
    llave.add_to_resource_policy(_declaracion(
        sid="LogsDelPronosticoConLaLlave", actions=[
            "kms:Encrypt", "kms:Decrypt", "kms:ReEncryptFrom", "kms:ReEncryptTo", "kms:GenerateDataKey",
            "kms:GenerateDataKeyWithoutPlaintext"],
        principals=[iam.ServicePrincipal(f"logs.{REGION}.amazonaws.com")], resources=["*"],
        # StringEquals on the exact group ARN: the group has a fixed name, and an ARN operator on this key is a
        # ValidatePolicy TYPE_MISMATCH warning.
        conditions={"StringEquals": {"kms:EncryptionContext:aws:logs:arn": grupo_arn}}))
    grupo = logs.LogGroup(pila, "LogsPronostico", log_group_name=GRUPO_PRONOSTICO, encryption_key=llave,
                          retention=logs.RetentionDays.ONE_WEEK, removal_policy=BORRADO)
    rol = iam.Role(pila, "RolPronostico", assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
                   description="Reads the budget semana19 for the dashboard widget (week 20, activity 9).",
                   inline_policies={"Pronostico": iam.PolicyDocument(statements=[
                       _declaracion(sid="LeerElPresupuesto", actions=["budgets:ViewBudget"],
                                    resources=[f"arn:{Aws.PARTITION}:budgets::{cuenta}:budget/{PRESUPUESTO}"]),
                       _declaracion(sid="EscribirSusLogs", actions=["logs:CreateLogStream", "logs:PutLogEvents"],
                                    resources=[f"{grupo_arn}:*"])])})
    codigo = (Path(__file__).resolve().parents[2] / "control" / "pronostico_presupuesto.py").read_text(encoding="utf-8")
    funcion = lambda_.Function(
        pila, "FuncionPronostico", function_name=FUNCION_PRONOSTICO, runtime=lambda_.Runtime.PYTHON_3_13,
        architecture=lambda_.Architecture.ARM_64,
        handler="index.handler", code=lambda_.Code.from_inline(codigo), timeout=Duration.seconds(10),
        memory_size=128, role=rol, log_group=grupo, reserved_concurrent_executions=1,
        description="CloudWatch custom widget: the budget semana19, actual and forecast (week 20, activity 9).")
    funcion.node.add_dependency(grupo)
    suprimir_iam5(rol, ["EscribirSusLogs"])
    NagSuppressions.add_resource_suppressions(funcion, [NagPackSuppression(
        id="AwsSolutions-L1", reason="Runtime Python 3.13, the latest approved for the lab (same as the rest of the stack's functions).")])
    saltar_checkov(funcion, {
        "CKV_AWS_117": "It only calls the public AWS Budgets endpoint; the control stack has no VPC (base, deployed after it, owns the VPC).",
        "CKV_AWS_116": "The dashboard invokes it synchronously; a dead-letter queue only applies to asynchronous invocations."})
    return funcion


def alertas(pila: Stack, correo: CfnParameter) -> None:
    """Week 20, activity 8 (ADR 0020): the alerts key, the topic and its email subscription, the four alarms and the
    dashboard. Their shape lives in tablero.py; this function only turns it into resources."""
    cuenta = Aws.ACCOUNT_ID
    de_alarmas_del_proyecto = {
        "StringEquals": {"aws:SourceAccount": cuenta},
        "ArnLike": {"aws:SourceArn": f"arn:{Aws.PARTITION}:cloudwatch:{REGION}:{cuenta}:alarm:semana19-*"}}
    cloudwatch_servicio = iam.ServicePrincipal("cloudwatch.amazonaws.com")
    # CloudWatch cannot publish to a topic under alias/aws/sns: that key's policy cannot grant it (ADR 0020 §4, option a).
    llave = kms.Key(
        pila, "LlaveAlertas", alias=T.ALIAS_LLAVE, enable_key_rotation=True, removal_policy=BORRADO,
        pending_window=Duration.days(CFG["ventana_borrado_llave_dias"]),
        description="Week 19 customer managed key: the alerts topic semana19-alertas (week 20, activity 8).",
        policy=iam.PolicyDocument(statements=[
            _declaracion(sid="RaizDeLaCuenta", actions=["kms:*"], resources=["*"],
                         principals=[iam.ArnPrincipal(f"arn:{Aws.PARTITION}:iam::{cuenta}:root")]),
            _declaracion(sid="AlarmasDelProyectoCifranAlPublicar", actions=["kms:Decrypt", "kms:GenerateDataKey*"],
                         resources=["*"], principals=[cloudwatch_servicio], conditions=de_alarmas_del_proyecto)]))
    tema = sns.Topic(pila, "TemaAlertas", topic_name=T.TEMA, master_key=llave, enforce_ssl=True,
                     display_name="semana19 alerts")
    tema.add_to_resource_policy(_declaracion(
        sid="SoloAlarmasDelProyectoPublican", actions=["sns:Publish"], resources=[tema.topic_arn],
        principals=[cloudwatch_servicio], conditions=de_alarmas_del_proyecto))
    sns.Subscription(pila, "AlertaPorCorreo", topic=tema, protocol=sns.SubscriptionProtocol.EMAIL,
                     endpoint=correo.value_as_string)
    pronostico = funcion_del_pronostico(pila, llave)

    umbral_hora = CfnParameter(
        pila, "UmbralGastoHoraUsd", type="Number", default=T.UMBRAL_GASTO_HORA_USD, min_value=0.01,
        description="Alarm semana19-gasto-por-hora: USD per hour, both routes (default 10% of the USD 10 weekly cap).")
    especificaciones = T.alarmas(umbral_consulta_usd=perillas.tope_de_la_tarea(presupuesto_de_la_tarea())["usd"],
                                 umbral_hora_usd=umbral_hora.value_as_number, accion=tema.topic_arn)
    alarmas_cfn = []
    for propiedades in especificaciones:
        nombre = propiedades["AlarmName"]
        alarma = cloudwatch.CfnAlarm(pila, "Alarma" + "".join(p.capitalize() for p in nombre.split("-")[1:]),
                                     comparison_operator=propiedades["ComparisonOperator"], evaluation_periods=1)
        for clave, valor in propiedades.items():
            alarma.add_property_override(clave, valor)
        alarmas_cfn.append(alarma)
    arns = [f"arn:{Aws.PARTITION}:cloudwatch:{REGION}:{cuenta}:alarm:{n}" for n in T.ALARMAS]
    tablero = cloudwatch.CfnDashboard(
        pila, "Tablero", dashboard_name=T.TABLERO,
        dashboard_body=pila.to_json_string(T.cuerpo_del_tablero(region=REGION, arns_alarmas=arns,
                                                                presupuesto_usd=PRESUPUESTO_USD,
                                                                arn_pronostico=pronostico.function_arn)))
    for alarma in alarmas_cfn:
        tablero.add_dependency(alarma)


def entorno_del_camino() -> dict:
    """The agent's tools path (activity 7), chosen at synth time: CAMINO_HERRAMIENTAS=directo (default) | gateway.
    The gateway's URL comes from the deployed semana19-gateway stack (S19_GATEWAY_URL, its output UrlGateway): the
    gateway depends on the tools function of this stack, so a reference the other way would be a cycle."""
    via = os.environ.get("CAMINO_HERRAMIENTAS") or "directo"
    if via not in ("directo", "gateway"):
        raise RuntimeError(f"unknown CAMINO_HERRAMIENTAS: {via}")
    if via == "directo":
        return {"CAMINO_HERRAMIENTAS": "directo"}
    url = os.environ.get("S19_GATEWAY_URL", "")
    if not url.startswith("https://") or not url.endswith("/mcp"):
        raise RuntimeError("CAMINO_HERRAMIENTAS=gateway needs S19_GATEWAY_URL (the UrlGateway output of semana19-gateway)")
    return {"CAMINO_HERRAMIENTAS": "gateway", "GATEWAY_URL": url}


def entorno_del_presupuesto() -> dict:
    """The agent's per-task budget (week 20, activity 1), chosen at synth time: PRESUPUESTO_TAREA=semana17 (default) |
    techo_semana20. The default adds no variable, so the week 19 templates do not change."""
    valor = presupuesto_de_la_tarea()
    return {} if valor == "semana17" else {"PRESUPUESTO_TAREA": valor}


def presupuesto_de_la_tarea() -> str:
    """PRESUPUESTO_TAREA of this synth (default semana17): the agent's per-task budget and the per-query alarm's
    threshold (week 20, activity 8) come from the same value. An unknown value stops the synth."""
    valor = os.environ.get("PRESUPUESTO_TAREA") or "semana17"
    if valor not in perillas.TOPES_TAREA:
        raise RuntimeError(f"unknown PRESUPUESTO_TAREA: {valor}")
    return valor


def limitar_etapa(etapa: apigwv2.CfnStage, api: apigwv2.HttpApi) -> None:
    """H1 (week 20, activity 6; ADR 0017): rate and burst per route from spike/perfiles.json, and the stage default for
    any route without its own. Each route setting names an existing route, so the stage waits for the routes."""
    limites = CAP["throttling"]
    rutas = [h for h in api.node.find_all() if isinstance(h, apigwv2.CfnRoute)]
    faltan = {r.route_key for r in rutas} - set(limites)
    if faltan:
        raise RuntimeError(f"routes without throttling in perfiles.json: {sorted(faltan)}")
    defecto = limites["$default"]
    etapa.default_route_settings = apigwv2.CfnStage.RouteSettingsProperty(
        throttling_rate_limit=defecto["rate"], throttling_burst_limit=defecto["burst"])
    etapa.route_settings = {r.route_key: {"ThrottlingRateLimit": limites[r.route_key]["rate"],
                                          "ThrottlingBurstLimit": limites[r.route_key]["burst"]} for r in rutas}
    for r in rutas:
        etapa.node.add_dependency(r)


def entorno_del_plazo() -> dict:
    """The loop's deadline and its margin (ADR 0018 (b)): the worker gives the loop the lower of PLAZO_BUCLE_S and what
    the invocation has left minus MARGEN_PLAZO_S."""
    plazo = CAP["plazo_bucle_s"]
    return {"PLAZO_BUCLE_S": str(plazo), "MARGEN_PLAZO_S": str(CAP["parametros"]["timeout_agente_s"] - plazo)}


def trazas_activas() -> bool:
    """Week 20, activity 7 (ADR 0019), chosen at synth time with TRAZAS_OTLP=on: active tracing on the questions, agent
    and tools functions, and the agent's copy of its spans to X-Ray's OTLP endpoint. The default (off) adds nothing,
    so the week 19 templates do not change."""
    valor = os.environ.get("TRAZAS_OTLP") or "off"
    if valor not in ("on", "off"):
        raise RuntimeError(f"unknown TRAZAS_OTLP: {valor}")
    return valor == "on"


def trazar(funcion: lambda_.Function, *, otlp: bool = False) -> list[str]:
    """With TRAZAS_OTLP=on: active tracing on the function and one statement, Sid TrazasAXRay, with the X-Ray writes
    on its role (xray:PutSpans too when it sends spans to the OTLP endpoint, `otlp`). Set on the CloudFormation
    resource instead of CDK's `tracing` argument, whose grant has no Sid and would not match the register. Returns
    the Sids to suppress for IAM5: none when off."""
    if not trazas_activas():
        return []
    funcion.node.default_child.tracing_config = lambda_.CfnFunction.TracingConfigProperty(mode="Active")
    acciones = ["xray:PutTraceSegments", "xray:PutTelemetryRecords", *(["xray:PutSpans"] if otlp else [])]
    funcion.add_to_role_policy(_declaracion(sid="TrazasAXRay", actions=acciones, resources=["*"]))
    return ["TrazasAXRay"]


def entorno_de_trazas() -> dict:
    return {"TRAZAS_OTLP": "on"} if trazas_activas() else {}


def entorno_de_falla_forzada() -> dict:
    """The live test's forced failure (activity 6, step 7), chosen at synth time with S19_FORZAR_FALLO=timeout|crash.
    Only the lab profile accepts it; the default adds no variable."""
    valor = os.environ.get("S19_FORZAR_FALLO")
    if not valor:
        return {}
    if PERFIL != "lab":
        raise RuntimeError("S19_FORZAR_FALLO exists only in the lab profile")
    if valor not in ("timeout", "crash"):
        raise RuntimeError(f"unknown S19_FORZAR_FALLO: {valor}")
    return {"S19_FORZAR_FALLO": valor, "S19_PERFIL": "lab"}


def entorno_del_red_team() -> dict:
    """The red-team fixtures (week 21, activity 2; ADR 0022), chosen at synth time with RED_TEAM=on|off for the agent
    and the tools functions. Only the lab profile accepts on; unset or off adds no variable, so the week 19 templates
    do not change. canarios.activo is the one place that reads the value."""
    _semana19_en_ruta()
    from infra.loader import canarios
    if not canarios.activo(os.environ):
        return {}
    if PERFIL != "lab":
        raise RuntimeError(f"{canarios.BANDERA} exists only in the lab profile")
    return {canarios.BANDERA: "on"}


def entorno_de_la_cache() -> dict:
    """Prompt caching for the agent (week 20, activity 3; ADR 0014), chosen at synth time: CACHE_PROMPT and CACHE_TTL
    override ia/config.py for one deploy (the activity 3 run: CACHE_PROMPT=historial). The defaults (off, 5m) add no
    variable, so the week 19 templates do not change."""
    c = _config()
    modo = os.environ.get("CACHE_PROMPT") or c.CACHE_PROMPT
    ttl = os.environ.get("CACHE_TTL") or c.CACHE_TTL
    if modo not in c.MODOS_CACHE:
        raise RuntimeError(f"unknown CACHE_PROMPT: {modo}")
    if ttl not in c.TTLS_CACHE:
        raise RuntimeError(f"unknown CACHE_TTL: {ttl}")
    return {**({} if modo == "off" else {"CACHE_PROMPT": modo}), **({} if ttl == "5m" else {"CACHE_TTL": ttl})}


def entorno_del_ruteo(perfiles_ruteo: dict[str, str] | None) -> dict:
    """The router for the agent (week 20, activity 4; ADR 0015): with RUTEO=r1, RUTEO and each candidate's application
    profile ARN in its variable; MODELO stays the agent's own. Off adds no variable, so today's template does not
    change."""
    if not perfiles_ruteo:
        return {}
    variables = _config().VARIABLE_POR_CANDIDATO
    return {"RUTEO": "r1", **{variables[m]: arn for m, arn in perfiles_ruteo.items() if variables[m] != "MODELO"}}


NOMBRE_GATEWAY = "semana19-gateway"


ESPERA_APROBACION_S = 24 * 3600
ESPERA_APROBACION_MINIMA_S = 60


def espera_de_aprobacion() -> int:
    """How long the workflow waits for a decision, in seconds: 24 h by default. Activity 8 deploys a short wait
    (S19_ESPERA_APROBACION_S, from 60 s) to show that an expired request writes no decision, and deploys back after.
    The token table's TTL (computo/aprobacion.py) stays 24 h, at least this wait."""
    crudo = os.environ.get("S19_ESPERA_APROBACION_S") or str(ESPERA_APROBACION_S)
    if not crudo.isdigit() or not ESPERA_APROBACION_MINIMA_S <= int(crudo) <= ESPERA_APROBACION_S:
        raise RuntimeError(f"S19_ESPERA_APROBACION_S must be an integer from {ESPERA_APROBACION_MINIMA_S} a "
                           f"{ESPERA_APROBACION_S}: {crudo}")
    return int(crudo)


def fase_del_gateway() -> str:
    """S19_GATEWAY_FASE=1 for the first creation only (see Gateway); empty or 2 is the final state."""
    fase = os.environ.get("S19_GATEWAY_FASE") or "2"
    if fase not in ("1", "2"):
        raise RuntimeError(f"unknown S19_GATEWAY_FASE: {fase}")
    return fase


def _esquema_cfn(e: dict):
    """A projected JSON schema (gateway/herramientas.json) as the target's SchemaDefinitionProperty."""
    return agentcore.CfnGatewayTarget.SchemaDefinitionProperty(
        type=e["type"], description=e.get("description"), required=e.get("required"),
        items=_esquema_cfn(e["items"]) if "items" in e else None,
        properties={n: _esquema_cfn(p) for n, p in e["properties"].items()} if "properties" in e else None)


class Gateway(Stack):
    """Activity 7: the AgentCore Gateway (MCP) in front of the SAME tools function, with its Cedar policy engine in
    ENFORCE mode. Its own stack, deployed and destroyed apart from computo.

    Inbound: CUSTOM_JWT with the pool's discovery URL, the app client (Cognito access tokens carry client_id, not aud)
    and the scope legado/leer. Outbound: GATEWAY_IAM_ROLE, the only option for a Lambda target; the role may invoke
    the tools function and nothing else, evaluate this engine's policies and use the base key through AgentCore.
    The gateway and the engine are encrypted with the base key. No search (no Search-API or Tool-Indexing charges).

    Two phases on the FIRST deploy only (S19_GATEWAY_FASE=1, then the default): creating a gateway with an engine
    checks that the role may already call AuthorizeAction on the engine AND on the new gateway's ARN, which ends in a
    random suffix (2026-11-18). Phase 1 creates the gateway without the engine and gives the role its exact ARN;
    the default phase attaches the engine in ENFORCE, and that update passes the same check. No wildcard.
    """

    def __init__(self, scope: Construct, id: str, *, llave: kms.IKey, herramientas: lambda_.IFunction,
                 id_usuarios: str, id_cliente: str, con_motor: bool = True, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from gateway import esquemas, politicas
        from herramientas import contrato

        motor = agentcore.CfnPolicyEngine(
            self, "MotorDePoliticas", name="semana19_politicas", encryption_key_arn=llave.key_arn,
            description="Week 19, activity 7: the gateway's Cedar policies (gateway/politicas/*.cedar).")
        rol = iam.Role(
            self, "RolGateway", description="Execution role of semana19-gateway: invokes the tools function only.",
            assumed_by=iam.ServicePrincipal("bedrock-agentcore.amazonaws.com", conditions={
                "StringEquals": {"aws:SourceAccount": Aws.ACCOUNT_ID},
                "ArnLike": {"aws:SourceArn": f"arn:{Aws.PARTITION}:bedrock-agentcore:{REGION}:{Aws.ACCOUNT_ID}:gateway/{NOMBRE_GATEWAY}-*"}}))
        rol.add_to_policy(_declaracion(sid="InvocarSoloHerramientas", actions=["lambda:InvokeFunction"],
                                       resources=[herramientas.function_arn]))
        # CreateGateway checks that the role may already evaluate the engine's policies (GenesisPolicyEngineCheck,
        # 2026-11-18): the engine's part goes in the default policy, which exists before the gateway.
        rol.add_to_policy(_declaracion(
            sid="EvaluarSuMotorDePoliticas", actions=["bedrock-agentcore:GetPolicyEngine",
                                                      "bedrock-agentcore:AuthorizeAction",
                                                      "bedrock-agentcore:PartiallyAuthorizeActions"],
            resources=[motor.attr_policy_engine_arn]))
        # AgentCore encrypts the target's configuration by calling KMS AS this role (session
        # GenesisMCPTargetTargetEncryption, 2026-11-18), not through the service: kms:ViaService is absent, so the
        # statement is scoped by the exact key instead.
        rol.add_to_policy(_declaracion(
            sid="LlaveBaseDelGateway", actions=["kms:Decrypt", "kms:GenerateDataKey", "kms:DescribeKey", "kms:CreateGrant"],
            resources=[llave.key_arn]))

        gateway = agentcore.CfnGateway(
            self, "Gateway", name=NOMBRE_GATEWAY, protocol_type="MCP", role_arn=rol.role_arn,
            authorizer_type="CUSTOM_JWT", kms_key_arn=llave.key_arn,
            description="Week 19, activity 7: MCP gateway to the tools function, Cedar policies in ENFORCE.",
            authorizer_configuration=agentcore.CfnGateway.AuthorizerConfigurationProperty(
                custom_jwt_authorizer=agentcore.CfnGateway.CustomJWTAuthorizerConfigurationProperty(
                    discovery_url=f"https://cognito-idp.{REGION}.amazonaws.com/{id_usuarios}/.well-known/openid-configuration",
                    allowed_clients=[id_cliente], allowed_scopes=["legado/leer"])),
            policy_engine_configuration=agentcore.CfnGateway.GatewayPolicyEngineConfigurationProperty(
                arn=motor.attr_policy_engine_arn, mode="ENFORCE") if con_motor else None)
        gateway.node.add_dependency(rol)
        # Policy evaluation needs both the engine and the gateway (policy-permissions.html): the gateway's part is
        # attached after the gateway exists (its ARN is not known before).
        evaluar = iam.Policy(self, "EvaluarPoliticas", roles=[rol], statements=[_declaracion(
            sid="EvaluarSusPoliticasEnElGateway",
            actions=["bedrock-agentcore:AuthorizeAction", "bedrock-agentcore:PartiallyAuthorizeActions"],
            resources=[gateway.attr_gateway_arn])])

        objetivo = agentcore.CfnGatewayTarget(
            self, "Herramientas", name=contrato.TARGET, gateway_identifier=gateway.attr_gateway_identifier,
            description="The tools function (describir_esquema, ejecutar_sql, proponer_orden_compra), its gateway adapter.",
            credential_provider_configurations=[agentcore.CfnGatewayTarget.CredentialProviderConfigurationProperty(
                credential_provider_type="GATEWAY_IAM_ROLE")],
            target_configuration=agentcore.CfnGatewayTarget.TargetConfigurationProperty(
                mcp=agentcore.CfnGatewayTarget.McpTargetConfigurationProperty(
                    lambda_=agentcore.CfnGatewayTarget.McpLambdaTargetConfigurationProperty(
                        lambda_arn=herramientas.function_arn,
                        tool_schema=agentcore.CfnGatewayTarget.ToolSchemaProperty(inline_payload=[
                            agentcore.CfnGatewayTarget.ToolDefinitionProperty(
                                name=d["name"], description=d["description"], input_schema=_esquema_cfn(d["inputSchema"]))
                            for d in esquemas.leer()])))))
        objetivo.node.add_dependency(evaluar)
        for nombre, texto in politicas.politicas().items():
            politica = agentcore.CfnPolicy(
                self, f"Politica{nombre.capitalize()}", name=nombre, policy_engine_id=motor.attr_policy_engine_id,
                validation_mode="FAIL_ON_ANY_FINDINGS", description=f"gateway/politicas/{nombre}.cedar",
                definition=agentcore.CfnPolicy.PolicyDefinitionProperty(cedar=agentcore.CfnPolicy.CedarPolicyProperty(
                    statement=politicas.con_gateway(texto, gateway.attr_gateway_arn))))
            politica.node.add_dependency(objetivo)   # validation checks the actions against the target's tools
        cdk.CfnOutput(self, "UrlGateway", value=gateway.attr_gateway_url)
        cdk.CfnOutput(self, "IdGateway", value=gateway.attr_gateway_identifier)


NOMBRE_AGENTE_COMPARACION = "semana19-agentes-comparacion"


def funciones_del_agente() -> list[dict]:
    """The action group's function details from the one schema source (gateway/herramientas.json), without the
    proposal's requester: on this path it comes from the session attributes the caller sets, never from the model."""
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from gateway import esquemas
    from herramientas import contrato
    salida = []
    for d in esquemas.leer():
        props = {n: e for n, e in d["inputSchema"].get("properties", {}).items() if n != contrato.SOLICITANTE}
        requeridos = set(d["inputSchema"].get("required", []))
        salida.append({"name": d["name"], "description": d["description"], "parameters": {
            n: {"type": e["type"], "description": e.get("description") or n, "required": n in requeridos}
            for n, e in props.items()}})
    return salida


def instruccion_del_agente(idioma: str = "es") -> str:
    """The system prompt of the pinned Prompt Management version (the same text semana19-ia publishes), rendered."""
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from ia.config import NOMBRE_EMPRESA
    from ia.peticion import renderizar
    return renderizar(_cargar_hoja("prompts_sistema.py").PROMPTS[idioma], {"nombre_empresa": NOMBRE_EMPRESA[idioma]})


class AgentesComparacion(Stack):
    """Activity 7, path (c): a Bedrock Agent over the SAME tools function, for the comparison only. Disposable:
    deployed for the run and destroyed first.

    The instruction is the Spanish system prompt of its pinned version; the guardrail is semana19-ia's at its fixed
    version; the model is config.MODELO_ID. One action group, executor = the tools function (its Bedrock Agents
    adapter). The role (with the boundary) may use the model, the guardrail and the base key through Bedrock; the
    function is reached through its resource policy, for this agent only. Prepared by CloudFormation (AutoPrepare)
    and published as an alias.
    """

    def __init__(self, scope: Construct, id: str, *, llave: kms.IKey, herramientas: lambda_.IFunction,
                 guardrail_id: str, guardrail_version: str, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from herramientas import contrato
        from ia.config import MODELO_ID

        arn_agentes = f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:agent/*"
        rol = iam.Role(
            self, "RolAgente", description="Service role of the comparison agent: model, guardrail and key only.",
            assumed_by=iam.ServicePrincipal("bedrock.amazonaws.com", conditions={
                "StringEquals": {"aws:SourceAccount": Aws.ACCOUNT_ID}, "ArnLike": {"aws:SourceArn": arn_agentes}}))
        rol.add_to_policy(_declaracion(
            sid="ModeloDelAgente", actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream",
                                            "bedrock:GetInferenceProfile", "bedrock:GetFoundationModel"],
            resources=arns_modelo_del_agente()))
        rol.add_to_policy(_declaracion(
            sid="GuardrailDelAgente", actions=["bedrock:ApplyGuardrail"],
            resources=[f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:guardrail/{guardrail_id}",
                       *arns_perfil_guardrail()]))
        rol.add_to_policy(_declaracion(
            sid="LlaveBaseViaBedrock", actions=["kms:Decrypt", "kms:GenerateDataKey", "kms:DescribeKey"],
            resources=[llave.key_arn], conditions={"StringEquals": {"kms:ViaService": f"bedrock.{REGION}.amazonaws.com"}}))

        agente = bedrock.CfnAgent(
            self, "Agente", agent_name=NOMBRE_AGENTE_COMPARACION, agent_resource_role_arn=rol.role_arn,
            foundation_model=MODELO_ID, instruction=instruccion_del_agente("es"), auto_prepare=True,
            customer_encryption_key_arn=llave.key_arn, idle_session_ttl_in_seconds=600,
            skip_resource_in_use_check_on_delete=True,
            description="Week 19, activity 7: path (c) of the tools comparison, disposable.",
            guardrail_configuration=bedrock.CfnAgent.GuardrailConfigurationProperty(
                guardrail_identifier=guardrail_id, guardrail_version=guardrail_version),
            action_groups=[bedrock.CfnAgent.AgentActionGroupProperty(
                action_group_name=contrato.TARGET, action_group_state="ENABLED",
                description="The tools function (describir_esquema, ejecutar_sql, proponer_orden_compra).",
                action_group_executor=bedrock.CfnAgent.ActionGroupExecutorProperty(lambda_=herramientas.function_arn),
                function_schema=bedrock.CfnAgent.FunctionSchemaProperty(functions=[
                    bedrock.CfnAgent.FunctionProperty(
                        name=f["name"], description=f["description"], require_confirmation="DISABLED",
                        parameters={n: bedrock.CfnAgent.ParameterDetailProperty(**p) for n, p in f["parameters"].items()})
                    for f in funciones_del_agente()]))])
        agente.node.add_dependency(rol)
        # The function's resource policy for this agent only (Bedrock invokes the executor as the service).
        permiso = lambda_.CfnPermission(
            self, "AgenteInvocaHerramientas", action="lambda:InvokeFunction", function_name=herramientas.function_arn,
            principal="bedrock.amazonaws.com", source_account=Aws.ACCOUNT_ID, source_arn=agente.attr_agent_arn)
        alias = bedrock.CfnAgentAlias(self, "Alias", agent_id=agente.attr_agent_id, agent_alias_name="comparacion",
                                      description="The prepared agent, as invoked by agentes/comparar.py.")
        alias.node.add_dependency(permiso)
        cdk.CfnOutput(self, "IdAgente", value=agente.attr_agent_id)
        cdk.CfnOutput(self, "IdAlias", value=alias.attr_agent_alias_id)


class Eval(Stack):
    """Activity 8: what the Bedrock model evaluation job (eval/juez_bedrock.py) needs, and nothing else.

    The bucket holds the judge's dataset and its output: SSE-KMS with the base key, public access blocked, TLS only,
    not versioned, objects expire after 7 days. juez_bedrock.py deletes its objects once it has downloaded the
    results, so the destroy finds it empty. The service role is assumed by Bedrock for this account's evaluation jobs
    only (judge-service-roles.html; trust conditions as automatic-service-roles.html shows them). It may invoke the
    judge model and read and write this bucket; the key only through S3. The job is created by Manuel's admin
    profile, which passes this role.
    """

    def __init__(self, scope: Construct, id: str, *, llave: kms.IKey, perfil_enriquecimiento: str, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)
        bucket = s3.Bucket(
            self, "Juez", encryption=s3.BucketEncryption.KMS, encryption_key=llave, bucket_key_enabled=True,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL, enforce_ssl=True, versioned=False,
            removal_policy=RemovalPolicy.DESTROY, auto_delete_objects=False,
            lifecycle_rules=[s3.LifecycleRule(id="caducan", expiration=Duration.days(7),
                                              abort_incomplete_multipart_upload_after=Duration.days(1)),
                             s3.LifecycleRule(id="caduca-lote", prefix=PREFIJO_LOTE, expiration=Duration.days(1))])
        NagSuppressions.add_resource_suppressions(bucket, [NagPackSuppression(
            id="AwsSolutions-S1", reason="Access logs off in the lab: the bucket only holds the judge's dataset and output, redacted, for one run; the events are in CloudTrail.")])
        saltar_checkov(bucket, {
            "CKV_AWS_18": "Access logs off in the lab, same as AwsSolutions-S1.",
            "CKV_AWS_21": "No versioning: the bucket is emptied when the run ends and destroyed with the stack."})
        rol = iam.Role(
            self, "RolJuez", description="Service role of the Bedrock judge (activity 8): judge model and this bucket only.",
            assumed_by=iam.ServicePrincipal("bedrock.amazonaws.com", conditions={
                "StringEquals": {"aws:SourceAccount": Aws.ACCOUNT_ID},
                "ArnLike": {"aws:SourceArn": f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:evaluation-job/*"}}))
        rol.add_to_policy(_declaracion(
            sid="ModeloDelJuez", actions=["bedrock:InvokeModel", "bedrock:CreateModelInvocationJob",
                                          "bedrock:StopModelInvocationJob"],
            resources=arns_modelo_del_juez()))
        rol.add_to_policy(_declaracion(sid="BucketDelJuez", actions=ACCIONES_S3_DEL_JUEZ,
                                       resources=[bucket.bucket_arn, bucket.arn_for_objects("*")]))
        rol.add_to_policy(_declaracion(
            sid="LlaveDelBucketViaS3", actions=["kms:Decrypt", "kms:GenerateDataKey", "kms:DescribeKey"],
            resources=[llave.key_arn], conditions={"StringEquals": {"kms:ViaService": f"s3.{REGION}.amazonaws.com"}}))
        suprimir_iam5(rol, ["BucketDelJuez"])
        self._rol_del_lote(bucket, llave, perfil_enriquecimiento)
        cdk.CfnOutput(self, "BucketJuez", value=bucket.bucket_name)
        cdk.CfnOutput(self, "ArnRolJuez", value=rol.role_arn)
        cdk.CfnOutput(self, "ArnLlave", value=llave.key_arn)


    def _rol_del_lote(self, bucket: s3.IBucket, llave: kms.IKey, perfil_enriquecimiento: str) -> None:
        """Week 20, activity 5 (ADR 0016): the batch job's service role (batch-iam-sr.html). Trusted by Bedrock for this
        account's batch jobs only; it reads the one input file, writes under the output prefix (Bedrock adds a folder per
        job id), lists this bucket, uses the base key only through S3, and invokes only the enrichment profile, its
        us. profile and the foundation model in the profile's Regions."""
        rol = iam.Role(
            self, "RolLote", description="Service role of the batch job (week 20 activity 5): its prefix the key and the enrichment profile only.",
            assumed_by=iam.ServicePrincipal("bedrock.amazonaws.com", conditions={
                "StringEquals": {"aws:SourceAccount": Aws.ACCOUNT_ID},
                "ArnLike": {"aws:SourceArn": f"arn:{Aws.PARTITION}:bedrock:{REGION}:{Aws.ACCOUNT_ID}:model-invocation-job/*"}}))
        rol.add_to_policy(_declaracion(sid="LeerEntradaDelLote", actions=["s3:GetObject"],
                                       resources=[bucket.arn_for_objects(ENTRADA_LOTE)]))
        rol.add_to_policy(_declaracion(sid="EscribirSalidaDelLote", actions=["s3:PutObject"],
                                       resources=[bucket.arn_for_objects(f"{SALIDA_LOTE}*")]))
        rol.add_to_policy(_declaracion(sid="ListarBucketDelLote", actions=["s3:ListBucket"], resources=[bucket.bucket_arn],
                                       conditions={"StringEquals": {"aws:ResourceAccount": Aws.ACCOUNT_ID}}))
        rol.add_to_policy(_declaracion(
            sid="LlaveDelLoteViaS3", actions=["kms:Decrypt", "kms:GenerateDataKey"], resources=[llave.key_arn],
            conditions={"StringEquals": {"kms:ViaService": f"s3.{REGION}.amazonaws.com"}}))
        rol.add_to_policy(_declaracion(sid="ModeloDelLote", actions=["bedrock:InvokeModel"],
                                       resources=[perfil_enriquecimiento, *arns_modelo_del_agente()]))
        suprimir_iam5(rol, ["EscribirSalidaDelLote"])
        cdk.CfnOutput(self, "ArnRolLote", value=rol.role_arn)


# Week 20, activity 5: the batch job's objects in the judge's bucket (correr.py uses the same names).
PREFIJO_LOTE = "lote/"
ENTRADA_LOTE = "lote/entrada/registros.jsonl"
SALIDA_LOTE = "lote/salida/"


def etiquetas(nombre_pila: str) -> dict[str, str]:
    """The cost allocation tags of every stack (week 20, preparation). `componente` is the stack's part of the name
    (control, base, datos, ia, computo, gateway, agentes-comparacion, eval); week 20's application inference profiles
    add agente, juez and enriquecimiento. Before week 20, only base and datos carried `proyecto` and `perfil`."""
    return {"proyecto": "semana19", "perfil": PERFIL, "componente": nombre_pila.removeprefix("semana19-")}


def construir(app: cdk.App) -> None:
    control = Control(app, "semana19-control", env=cdk.Environment(region=REGION))
    base = Base(app, "semana19-base", env=cdk.Environment(region=REGION),
                synthesizer=cdk.DefaultStackSynthesizer(qualifier="s19"))
    datos = Datos(app, "semana19-datos", red=base.red, llave=base.llave, env=cdk.Environment(region=REGION),
                  synthesizer=cdk.DefaultStackSynthesizer(qualifier="s19"))
    ia = Ia(app, "semana19-ia", llave=base.llave, env=cdk.Environment(region=REGION),
            synthesizer=cdk.DefaultStackSynthesizer(qualifier="s19"))
    pilas = [control, base, datos, ia]
    if os.environ.get("COMPUTO") == "1" and not modo_lote():   # LOTE=1 wins: desplegar.sh exports COMPUTO=1 always
        computo = Computo(app, "semana19-computo", llave=base.llave, red=base.red, bd=datos.bd, sg_bd=datos.sg_bd,
                          kb=datos.kb,
                          sg_endpoints=base.sg_endpoints, guardrail_id=ia.guardrail_id,
                          guardrail_version=ia.guardrail_version,
                          perfil_agente=ia.perfiles["agente"] if usar_perfil_de_aplicacion() else None,
                          perfiles_ruteo={m: ia.perfiles[_config().PERFIL_POR_CANDIDATO[m]] for m in candidatos_del_ruteo()},
                          env=cdk.Environment(region=REGION), synthesizer=cdk.DefaultStackSynthesizer(qualifier="s19"))
        gateway = Gateway(app, "semana19-gateway", llave=base.llave, herramientas=computo.herramientas,
                          id_usuarios=computo.id_usuarios, id_cliente=computo.id_cliente,
                          con_motor=fase_del_gateway() != "1",
                          env=cdk.Environment(region=REGION), synthesizer=cdk.DefaultStackSynthesizer(qualifier="s19"))
        agentes = AgentesComparacion(app, NOMBRE_AGENTE_COMPARACION, llave=base.llave, herramientas=computo.herramientas,
                                     guardrail_id=ia.guardrail_id, guardrail_version=ia.guardrail_version,
                                     env=cdk.Environment(region=REGION),
                                     synthesizer=cdk.DefaultStackSynthesizer(qualifier="s19"))
        pilas += [computo, gateway, agentes]
    if os.environ.get("COMPUTO") == "1" or modo_lote():
        pilas.append(Eval(app, "semana19-eval", llave=base.llave, perfil_enriquecimiento=ia.perfiles["enriquecimiento"],
                          env=cdk.Environment(region=REGION), synthesizer=cdk.DefaultStackSynthesizer(qualifier="s19")))
    for pila in pilas:
        for clave, valor in etiquetas(pila.stack_name).items():
            Tags.of(pila).add(clave, valor)
        Aspects.of(pila).add(AplicarLimite())
        Aspects.of(pila).add(RetencionDeLogs())
        Aspects.of(pila).add(OmitirCheckovEnProveedorCdk())
        Aspects.of(pila).add(AwsSolutionsChecks(verbose=True))


if __name__ == "__main__":
    app = cdk.App()
    construir(app)
    app.synth()
