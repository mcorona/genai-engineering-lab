"""Week 19, activity 1: inventory of everything the week 19 stack could leave behind. Read-only ($0, no model).

A resource counts when it has the tag proyecto=semana19 (Resource Groups Tagging API) OR its name starts with semana19
(or CDKToolkit for the bootstrap stack, with its qualifier). Each category is queried on its own; a category that
cannot be read is reported as NO MEDIDO, never as 0, and then "quedan" is "revisar", not "nada".

    uv run --group semana19 python semana-19/infra/inventario.py --perfil <operador> [--region us-east-1]

Output is JSON with counts per category and only names or IDs (never ARNs, account IDs or keys).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "cdk"))
import tablero  # noqa: E402  week 20, activity 8: the alerts names live in one place (ADR 0020)

PREFIJO = "semana19"
ETIQUETA = ("proyecto", "semana19")
BOOTSTRAP = "CDKToolkit"


def _nombre_de(tags_list, clave="Name"):
    for t in tags_list or []:
        if t.get("Key") == clave:
            return t.get("Value", "")
    return ""


def categorias(sesion, region: str) -> dict:
    """Returns {categoria: callable -> list of names}. Each callable may raise; the caller records it."""
    def cf():
        cli = sesion.client("cloudformation", region_name=region)
        nombres = []
        pag = cli.get_paginator("list_stacks")
        for pagina in pag.paginate(StackStatusFilter=[s for s in cli.meta.service_model.shape_for("StackStatus").enum
                                                    if not s.startswith("DELETE_")]):
            for s in pagina["StackSummaries"]:
                n = s["StackName"]
                if n.startswith(PREFIJO) or n.startswith(BOOTSTRAP):
                    nombres.append(n)
        return nombres

    def roles():
        cli = sesion.client("iam")
        pag = cli.get_paginator("list_roles")
        return [r["RoleName"] for p in pag.paginate() for r in p["Roles"] if r["RoleName"].startswith(PREFIJO)]

    def kms():
        cli = sesion.client("kms", region_name=region)
        out = []
        for p in cli.get_paginator("list_aliases").paginate():
            for a in p["Aliases"]:
                if a["AliasName"].startswith(f"alias/{PREFIJO}"):
                    out.append(a["AliasName"])
        return out

    def vpcs():
        cli = sesion.client("ec2", region_name=region)
        out = []
        for v in cli.describe_vpcs()["Vpcs"]:
            if _nombre_de(v.get("Tags")).startswith(PREFIJO) or any(
                    t["Key"] == ETIQUETA[0] and t["Value"] == ETIQUETA[1] for t in v.get("Tags", [])):
                out.append(v["VpcId"])
        return out

    def subredes():
        cli = sesion.client("ec2", region_name=region)
        out = []
        for p in cli.get_paginator("describe_subnets").paginate():
            for s in p["Subnets"]:
                if _nombre_de(s.get("Tags")).startswith(PREFIJO) or any(
                        t["Key"] == ETIQUETA[0] and t["Value"] == ETIQUETA[1] for t in s.get("Tags", [])):
                    out.append(s["SubnetId"])
        return out

    def security_groups():
        cli = sesion.client("ec2", region_name=region)
        out = []
        for p in cli.get_paginator("describe_security_groups").paginate():
            for g in p["SecurityGroups"]:
                if g["GroupName"].startswith(PREFIJO) or any(
                        t["Key"] == ETIQUETA[0] and t["Value"] == ETIQUETA[1] for t in g.get("Tags", [])):
                    out.append(g["GroupId"])
        return out

    def endpoints():
        cli = sesion.client("ec2", region_name=region)
        out = []
        for p in cli.get_paginator("describe_vpc_endpoints").paginate():
            for e in p["VpcEndpoints"]:
                if any(t["Key"] == ETIQUETA[0] and t["Value"] == ETIQUETA[1] for t in e.get("Tags", [])):
                    out.append(e["VpcEndpointId"])
        return out

    def lambdas():
        cli = sesion.client("lambda", region_name=region)
        return [f["FunctionName"] for p in cli.get_paginator("list_functions").paginate()
                for f in p["Functions"] if f["FunctionName"].startswith(PREFIJO)]

    def state_machines():
        cli = sesion.client("stepfunctions", region_name=region)
        return [m["name"] for p in cli.get_paginator("list_state_machines").paginate()
                for m in p["stateMachines"] if m["name"].startswith(PREFIJO)]

    def apis_http():
        cli = sesion.client("apigatewayv2", region_name=region)
        return [a["Name"] for a in cli.get_apis()["Items"] if a["Name"].startswith(PREFIJO)]

    def apis_rest():
        cli = sesion.client("apigateway", region_name=region)
        return [a["name"] for p in cli.get_paginator("get_rest_apis").paginate()
                for a in p["items"] if a["name"].startswith(PREFIJO)]

    def user_pools():
        cli = sesion.client("cognito-idp", region_name=region)
        out, token = [], None
        while True:
            kw = {"MaxResults": 60}
            if token:
                kw["NextToken"] = token
            r = cli.list_user_pools(**kw)
            out += [u["Name"] for u in r["UserPools"] if u["Name"].startswith(PREFIJO)]
            token = r.get("NextToken")
            if not token:
                return out

    def rds():
        cli = sesion.client("rds", region_name=region)
        inst = [d["DBInstanceIdentifier"] for p in cli.get_paginator("describe_db_instances").paginate()
                for d in p["DBInstances"] if d["DBInstanceIdentifier"].startswith(PREFIJO)]
        clus = [c["DBClusterIdentifier"] for p in cli.get_paginator("describe_db_clusters").paginate()
                for c in p["DBClusters"] if c["DBClusterIdentifier"].startswith(PREFIJO)]
        return {"instancias": inst, "clusters": clus}

    def buckets():
        cli = sesion.client("s3")
        return [b["Name"] for b in cli.list_buckets()["Buckets"] if b["Name"].startswith(PREFIJO)]

    def vector_buckets():
        cli = sesion.client("s3vectors", region_name=region)
        out, token = [], None
        while True:
            kw = {"prefix": PREFIJO}
            if token:
                kw["nextToken"] = token
            r = cli.list_vector_buckets(**kw)
            out += [b["vectorBucketName"] for b in r.get("vectorBuckets", [])]
            token = r.get("nextToken")
            if not token:
                return out

    def kbs():
        cli = sesion.client("bedrock-agent", region_name=region)
        return [k["name"] for p in cli.get_paginator("list_knowledge_bases").paginate()
                for k in p["knowledgeBaseSummaries"] if k["name"].startswith(PREFIJO)]

    def guardrails():
        cli = sesion.client("bedrock", region_name=region)
        return [g["name"] for p in cli.get_paginator("list_guardrails").paginate()
                for g in p["guardrails"] if g["name"].startswith(PREFIJO)]

    def prompts():
        cli = sesion.client("bedrock-agent", region_name=region)
        return [p_["name"] for p in cli.get_paginator("list_prompts").paginate()
                for p_ in p["promptSummaries"] if p_["name"].startswith(PREFIJO)]

    def gateways():
        cli = sesion.client("bedrock-agentcore-control", region_name=region)
        return [g["name"] for p in cli.get_paginator("list_gateways").paginate()
                for g in p["items"] if g["name"].startswith(PREFIJO)]

    def motores_de_politicas():   # activity 7: the gateway's Cedar policy engine (its name uses _ : semana19_politicas)
        cli = sesion.client("bedrock-agentcore-control", region_name=region)
        out, token = [], None
        while True:
            r = cli.list_policy_engines(**({"nextToken": token} if token else {}))
            out += [m["name"] for m in r.get("policyEngines", []) if m["name"].startswith(PREFIJO)]
            token = r.get("nextToken")
            if not token:
                return out

    def agentes_bedrock():        # activity 7: the comparison agent (semana19-agentes-comparacion)
        cli = sesion.client("bedrock-agent", region_name=region)
        return [a["agentName"] for p in cli.get_paginator("list_agents").paginate()
                for a in p["agentSummaries"] if a["agentName"].startswith(PREFIJO)]

    def perfiles_de_aplicacion():   # week 20, activity 2: the application inference profiles of stack semana19-ia
        cli = sesion.client("bedrock", region_name=region)
        return [p_["inferenceProfileName"] for p in cli.get_paginator("list_inference_profiles").paginate(
                typeEquals="APPLICATION") for p_ in p["inferenceProfileSummaries"]
                if p_["inferenceProfileName"].startswith(PREFIJO)]

    def trabajos_de_evaluacion():   # activity 8: the judge's jobs (juez_bedrock.py), deleted by vaciar_eval.py
        cli = sesion.client("bedrock", region_name=region)
        return [j["jobName"] for p in cli.get_paginator("list_evaluation_jobs").paginate(nameContains=PREFIJO)
                for j in p["jobSummaries"] if j["jobName"].startswith(PREFIJO)]

    def trabajos_lote_sin_terminar():   # week 20, activity 5: a batch job still running is left over
        return trabajos_de_lote(sesion.client("bedrock", region_name=region))["sin_terminar"]

    def trabajos_lote_terminados():     # an ended job stays listed as a record: no delete API, no storage, no price
        return trabajos_de_lote(sesion.client("bedrock", region_name=region))["terminados"]

    def runtimes():
        cli = sesion.client("bedrock-agentcore-control", region_name=region)
        return [r["agentRuntimeName"] for p in cli.get_paginator("list_agent_runtimes").paginate()
                for r in p["agentRuntimes"] if r["agentRuntimeName"].startswith(PREFIJO)]

    def log_groups():
        cli = sesion.client("logs", region_name=region)
        out = []
        for p in cli.get_paginator("describe_log_groups").paginate():
            for g in p["logGroups"]:
                n = g["logGroupName"]
                if PREFIJO in n:
                    out.append(n)
        return out

    def etiquetados():
        cli = sesion.client("resourcegroupstaggingapi", region_name=region)
        out = []
        for p in cli.get_paginator("get_resources").paginate(
                TagFilters=[{"Key": ETIQUETA[0], "Values": [ETIQUETA[1]]}]):
            out += [id_de_arn(r["ResourceARN"]) for r in p["ResourceTagMappingList"]]
        return out

    def presupuestos():
        cli = sesion.client("budgets", region_name="us-east-1")
        cuenta = sesion.client("sts").get_caller_identity()["Account"]
        return [b["BudgetName"] for p in cli.get_paginator("describe_budgets").paginate(AccountId=cuenta)
                for b in p["Budgets"] if b["BudgetName"].startswith(PREFIJO)]

    def temas_sns():              # week 20, activity 8: the alerts topic of the control stack
        cli = sesion.client("sns", region_name=region)
        return [n for p in cli.get_paginator("list_topics").paginate() for t in p["Topics"]
                if (n := t["TopicArn"].split(":")[-1]).startswith(PREFIJO)]

    def alarmas_cloudwatch():     # week 20, activity 8: the four alarms of the control stack
        cli = sesion.client("cloudwatch", region_name=region)
        return [a["AlarmName"] for p in cli.get_paginator("describe_alarms").paginate(AlarmNamePrefix=PREFIJO)
                for a in [*p["MetricAlarms"], *p["CompositeAlarms"]] if a["AlarmName"].startswith(PREFIJO)]

    def tableros_cloudwatch():    # week 20, activity 8: the dashboard of the control stack
        cli = sesion.client("cloudwatch", region_name=region)
        return [d["DashboardName"] for p in cli.get_paginator("list_dashboards").paginate(DashboardNamePrefix=PREFIJO)
                for d in p["DashboardEntries"] if d["DashboardName"].startswith(PREFIJO)]

    def acciones_presupuesto():
        cli = sesion.client("budgets", region_name="us-east-1")
        cuenta = sesion.client("sts").get_caller_identity()["Account"]
        out = []
        for p in cli.get_paginator("describe_budget_actions_for_account").paginate(AccountId=cuenta):
            out += [a["BudgetName"] for a in p["Actions"] if a["BudgetName"].startswith(PREFIJO)]
        return out

    def politicas_iam():
        cli = sesion.client("iam")
        return [pol["PolicyName"] for p in cli.get_paginator("list_policies").paginate(Scope="Local")
                for pol in p["Policies"] if pol["PolicyName"].startswith(PREFIJO)]

    def flow_logs():
        cli = sesion.client("ec2", region_name=region)
        return [f["FlowLogId"] for p in cli.get_paginator("describe_flow_logs").paginate()
                for f in p["FlowLogs"] if (f.get("LogGroupName") or "").startswith(f"/{PREFIJO}/")]

    def endpoints_por_vpc():
        cli = sesion.client("ec2", region_name=region)
        vpcs_propias = set(vpcs())
        out = []
        for p in cli.get_paginator("describe_vpc_endpoints").paginate():
            for e in p["VpcEndpoints"]:
                if e["VpcId"] in vpcs_propias:
                    out.append(f"{e['VpcEndpointType']}:{e['ServiceName'].split('.')[-1]}")
        return out

    def llaves_pendientes_borrado():
        # CloudFormation deletes the alias together with the key, so the search is by state, not by alias.
        # A key belongs to the project when its description says so or it carries the tag proyecto=semana19.
        cli = sesion.client("kms", region_name=region)
        out = []
        for p in cli.get_paginator("list_keys").paginate():
            for k in p["Keys"]:
                meta = cli.describe_key(KeyId=k["KeyId"])["KeyMetadata"]
                if meta.get("KeyManager") != "CUSTOMER" or meta.get("KeyState") != "PendingDeletion":
                    continue
                desc = meta.get("Description", "")
                es_del_proyecto = desc.startswith("Week 19")
                if not es_del_proyecto:
                    etiquetas = cli.list_resource_tags(KeyId=k["KeyId"]).get("Tags", [])
                    es_del_proyecto = any(e["TagKey"] == "proyecto" and e["TagValue"] == "semana19" for e in etiquetas)
                if es_del_proyecto:
                    out.append(f"{k['KeyId'][:8]} borrado {meta['DeletionDate'].date().isoformat()}")
        return out

    return {
        "stacks_cloudformation": cf, "roles_iam": roles, "llaves_kms_por_alias": kms,
        "vpcs": vpcs, "subredes": subredes, "security_groups": security_groups, "endpoints_vpc": endpoints,
        "lambdas": lambdas, "state_machines": state_machines, "apis_http": apis_http, "apis_rest": apis_rest,
        "user_pools": user_pools, "rds": rds, "buckets_s3": buckets, "vector_buckets_s3vectors": vector_buckets,
        "knowledge_bases": kbs, "guardrails": guardrails, "prompts": prompts, "gateways_agentcore": gateways,
        "motores_de_politicas_agentcore": motores_de_politicas, "agentes_bedrock": agentes_bedrock,
        "trabajos_evaluacion_bedrock": trabajos_de_evaluacion, "trabajos_lote_sin_terminar": trabajos_lote_sin_terminar, "trabajos_lote_terminados": trabajos_lote_terminados, "perfiles_inferencia_aplicacion": perfiles_de_aplicacion, "runtimes_agentcore": runtimes, "log_groups": log_groups,
        "etiquetados_tagging_api": etiquetados,
        "presupuestos": presupuestos, "acciones_presupuesto": acciones_presupuesto,
        "politicas_iam_locales": politicas_iam, "flow_logs": flow_logs,
        "endpoints_por_vpc": endpoints_por_vpc, "llaves_pendientes_borrado": llaves_pendientes_borrado,
        "temas_sns": temas_sns, "alarmas_cloudwatch": alarmas_cloudwatch, "tableros_cloudwatch": tableros_cloudwatch,
    }


def contar(valor) -> int:
    if isinstance(valor, dict):
        return sum(len(v) for v in valor.values())
    return len(valor)


# Leftovers that are allowed after a teardown, by category. The bootstrap and the control stack are allowed only
# when they are kept (--con-control). A pending-deletion key is allowed with its date (free while pending: D, see
# resultados/base.md). The read-only role of activity 1 is registered as an exception (linea_base.md section 9).
# Week 20, activity 5 (ADR 0016): the batch jobs correr.py names semana19-lote-<time>, and the states they end in
# (ModelInvocationJobSummary, read 2026-11-29).
PREFIJO_LOTE = "semana19-lote-"
TERMINALES_LOTE = {"Completed", "PartiallyCompleted", "Failed", "Stopped", "Expired"}


def trabajos_de_lote(bedrock) -> dict[str, list[str]]:
    nombres = {"sin_terminar": [], "terminados": []}
    for p in bedrock.get_paginator("list_model_invocation_jobs").paginate(nameContains=PREFIJO_LOTE.rstrip("-")):
        for j in p.get("invocationJobSummaries", []):
            if j["jobName"].startswith(PREFIJO_LOTE):
                nombres["terminados" if j["status"] in TERMINALES_LOTE else "sin_terminar"].append(j["jobName"])
    return nombres


def permitidos(con_control: bool, con_base: bool = False) -> dict:
    base = {
        "roles_iam": {"semana19-lectura"},
        "llaves_pendientes_borrado": None,  # any name; the date is in the name
        "trabajos_lote_terminados": None,   # week 20, activity 5: history, not a resource (ADR 0016 section 6)
    }
    if con_control:
        base.update({
            "stacks_cloudformation": {"semana19-control"},
            "presupuestos": {"semana19"},
            "acciones_presupuesto": {"semana19"},
            "politicas_iam_locales": {"semana19-limite", "semana19-congelar", "semana19-cfn-exec",
                                   "semana19-cfn-exec-datos", "semana19-cfn-exec-ia",
                                   "semana19-cfn-exec-computo", "semana19-cfn-exec-agentes"},  # owned by semana19-control (its ArnEjecucionCfn* outputs)
            "roles_iam": {"semana19-lectura", "semana19-despliegue", "semana19-accion-presupuesto", "semana19-flow-logs"},
            # With the control kept, the tag search also finds the control's own resources: reported, not judged.
            "etiquetados_tagging_api": None,
            # Week 20, activity 8 (ADR 0020): the alerts key, topic, alarms and dashboard belong to the control stack.
            "llaves_kms_por_alias": {tablero.ALIAS_LLAVE},
            "temas_sns": {tablero.TEMA},
            "alarmas_cloudwatch": set(tablero.ALARMAS),
            "tableros_cloudwatch": {tablero.TABLERO},
        })
    if con_base:
        # Before the teardown only: the base stack is up on purpose, so its resources are listed as expected.
        # After the teardown this flag is not passed, and any leftover is reported as unexpected.
        base.update({
            "stacks_cloudformation": {"semana19-control", "semana19-base", "semana19-cdktoolkit"},
            "roles_iam": None, "lambdas": None, "vpcs": None, "subredes": None, "security_groups": None,
            "endpoints_vpc": None, "endpoints_por_vpc": None, "log_groups": None, "flow_logs": None,
            "llaves_kms_por_alias": None,
        })
    return base


def id_de_arn(arn: str) -> str:
    """The resource id at the end of an ARN, keeping a version suffix: prompt/ZF4KNSIULX:1 is ZF4KNSIULX:1, not 1."""
    return arn.split(":", 5)[-1].split("/")[-1]


def explicar_etiquetados(ids: list[str], llaves_pendientes: list[str], vigente) -> tuple[list[str], dict[str, list[str]]]:
    """Activity 8 (teardown of 2026-11-19): the Tagging API keeps listing what is gone or pending deletion.

    A tagged id is explained, and not judged, when it is a project key already pending deletion (the
    llaves_pendientes_borrado category, by its first 8 characters) or when its own service says it no longer exists
    (`vigente(id)` is False: see `vigente_por_id`). Anything else, and anything `vigente` cannot check (None),
    stays unexpected. Returns (still unexpected, explained by reason)."""
    pendientes = {n.split(" ", 1)[0] for n in llaves_pendientes}
    quedan, explicados = [], {"llave_pendiente_de_borrado": [], "ya_no_existe": []}
    for i in ids:
        if i[:8] in pendientes:
            explicados["llave_pendiente_de_borrado"].append(i)
        elif vigente(i) is False:
            explicados["ya_no_existe"].append(i)
        else:
            quedan.append(i)
    return quedan, {k: v for k, v in explicados.items() if v}


def vigente_ec2(sesion, region: str):
    """True or False for a VPC endpoint (vpce-) or a flow log (fl-) id, asked to EC2 by id; None for any other id."""
    cli = sesion.client("ec2", region_name=region)

    def vigente(i: str):
        try:
            if i.startswith("vpce-"):
                return any(e["State"].lower() not in ("deleted", "deleting")
                           for e in cli.describe_vpc_endpoints(VpcEndpointIds=[i])["VpcEndpoints"])
            if i.startswith("fl-"):
                return bool(cli.describe_flow_logs(FlowLogIds=[i])["FlowLogs"])
        except Exception as exc:  # noqa: BLE001 - only "not found" means gone; any other error is not a proof
            return False if "NotFound" in type(exc).__name__ + str(exc) else None
        return None
    return vigente


PROMPT_ID = re.compile(r"^[A-Z0-9]{10}(:(\d+|DRAFT))?$")
PERFIL_APLICACION_ID = re.compile(r"^[a-z0-9]{12}$")   # an application inference profile's id (week 20)
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def _no_existe(exc: Exception) -> bool:
    return "NotFound" in type(exc).__name__ + str(exc)


def vigente_por_id(sesion, region: str, ec2=None):
    """Week 20 (teardown of 2026-11-23): the ids the ia and computo stacks leave in the Tagging API, besides EC2's.

    True or False, asked to each service by id: Bedrock prompts and their versions, Cognito user pools, and a UUID as
    a KMS key (False only when KMS does not know it) and then as a budget action. None for any other id, and on any
    error other than "not found", so an id that cannot be checked stays unexpected."""
    ec2 = ec2 or vigente_ec2(sesion, region)

    def vigente(i: str):
        if i.startswith(("vpce-", "fl-")):
            return ec2(i)
        try:
            if PROMPT_ID.match(i):
                ident, _, version = i.partition(":")
                kw = {"promptIdentifier": ident, **({"promptVersion": version} if version else {})}
                sesion.client("bedrock-agent", region_name=region).get_prompt(**kw)
                return True
            if PERFIL_APLICACION_ID.match(i):
                sesion.client("bedrock", region_name=region).get_inference_profile(inferenceProfileIdentifier=i)
                return True
            if i.startswith(f"{region}_"):
                sesion.client("cognito-idp", region_name=region).describe_user_pool(UserPoolId=i)
                return True
            if UUID.match(i):
                try:
                    estado = sesion.client("kms", region_name=region).describe_key(KeyId=i)["KeyMetadata"]["KeyState"]
                    return None if estado == "PendingDeletion" else True   # pending keys are explained by name
                except Exception as exc:  # noqa: BLE001
                    if not _no_existe(exc):
                        return None
                cuenta = sesion.client("sts").get_caller_identity()["Account"]
                acciones = sesion.client("budgets", region_name="us-east-1").get_paginator(
                    "describe_budget_actions_for_account").paginate(AccountId=cuenta)
                return i in {a["ActionId"] for p in acciones for a in p["Actions"]}
        except Exception as exc:  # noqa: BLE001 - only "not found" means gone; any other error is not a proof
            return False if _no_existe(exc) else None
        return None
    return vigente


# Activity 7's disposable stacks: after destruir.sh --solo-actividad7 these categories must be empty.
CATEGORIAS_ACTIVIDAD7 = ("gateways_agentcore", "motores_de_politicas_agentcore", "agentes_bedrock")
# Activity 8's resources live in the control stack: with --con-control they are expected, after --todo none is left.
CATEGORIAS_ACTIVIDAD8 = ("temas_sns", "alarmas_cloudwatch", "tableros_cloudwatch")


def inventario(sesion, region: str, con_control: bool = False, con_base: bool = False,
               solo: tuple[str, ...] | None = None) -> dict:
    resultado, no_medido = {}, []
    for nombre, fn in categorias(sesion, region).items():
        if solo is not None and nombre not in solo:
            continue
        try:
            valor = fn()
            resultado[nombre] = {"conteo": contar(valor), "nombres": valor}
        except Exception as exc:  # noqa: BLE001 - recorded, never counted as zero
            no_medido.append({"categoria": nombre, "error": type(exc).__name__, "detalle": str(exc)[:120]})
    reglas = permitidos(con_control, con_base)
    esperados, inesperados = {}, {}
    a_juzgar = resultado   # por_categoria and total keep the raw counts; only the judgment uses the explained list
    etiquetados = resultado.get("etiquetados_tagging_api")
    if etiquetados and etiquetados["conteo"] and reglas.get("etiquetados_tagging_api", ()) is not None:
        llaves = (resultado.get("llaves_pendientes_borrado") or {}).get("nombres") or []
        quedan_ids, explicados = explicar_etiquetados(etiquetados["nombres"], llaves, vigente_por_id(sesion, region))
        if explicados:
            esperados["etiquetados_tagging_api_explicados"] = explicados
        a_juzgar = {**resultado, "etiquetados_tagging_api": {"conteo": len(quedan_ids), "nombres": quedan_ids}}
    for cat, datos in a_juzgar.items():
        if datos["conteo"] == 0:
            continue
        if cat in reglas and reglas[cat] is None:
            esperados[cat] = datos["nombres"]
            continue
        if cat in reglas:
            ok = [n for n in datos["nombres"] if (n if isinstance(n, str) else str(n)) in reglas[cat]]
            fuera = [n for n in datos["nombres"] if n not in ok]
            if ok:
                esperados[cat] = ok
            if fuera:
                inesperados[cat] = fuera
        else:
            inesperados[cat] = datos["nombres"]
    quedan = "nada" if not inesperados and not no_medido else "revisar"
    total = sum(v["conteo"] for v in resultado.values())
    return {"fecha": date.today().isoformat(), "region": region, "con_control": con_control, "solo": list(solo or []),
            "por_categoria": {k: v["conteo"] for k, v in resultado.items()}, "total": total,
            "esperados": esperados, "inesperados": inesperados,
            "no_medido": no_medido, "quedan": quedan}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--perfil", "--profile", required=True, help="read-only profile (operator)", metavar="PROFILE")
    ap.add_argument("--region", default="us-east-1")
    ap.add_argument("--con-control", "--with-control", action="store_true", help="the control stack stays (it was not --todo)")
    ap.add_argument("--con-base", "--with-base", action="store_true", help="before the teardown: the base stack is up on purpose")
    ap.add_argument("--solo-actividad7", "--activity7-only", action="store_true",
                    help="only the categories of the disposable activity 7 stacks (they must be empty)")
    a = ap.parse_args()
    import boto3
    sesion = boto3.Session(profile_name=a.perfil, region_name=a.region)
    informe = inventario(sesion, a.region, con_control=a.con_control, con_base=a.con_base,
                         solo=CATEGORIAS_ACTIVIDAD7 if a.solo_actividad7 else None)
    print(json.dumps(informe, indent=2, ensure_ascii=False))
    return 0 if informe["quedan"] == "nada" else 1


if __name__ == "__main__":
    sys.exit(main())
