"""Activity 7: three small live checks on Amazon Bedrock (exam skills 1.6.6, 2.4.2, 2.5.1, 2.5.2, 2.5.6 and 4.3.2).

1. ConverseStream: the time to the first text against the whole answer, and one stream cut on purpose.
2. Model invocation logging: the same calls found again with CloudWatch Logs Insights, with their tokens.
3. Bedrock Flows: a prompt classifies a message and a condition sends it to one of two prompts.

    python semana-23/live/bedrock_checks.py                              the plan and its worst case; no AWS call
    python semana-23/live/bedrock_checks.py --yes --profile <profile>    the run (paid, capped at CAP_USD)
    python semana-23/live/bedrock_checks.py --clean --profile <profile>  delete what an interrupted run left

Money: before each model call, its worst case (one token for every two characters in, the token limit out) is reserved
against the cap, and the SDK's own retries are off for the calls that cost.

Invocation logging is one setting for the whole account and Region. If it is already on, the script refuses to start, so
"restoring" it means turning it off. Everything created has a fixed name and is deleted at the end, also after an error or
Ctrl+C; then the script asks AWS what is left. All the text sent is invented.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

OUTPUT = Path(__file__).absolute().parents[1] / "results" / "live_checks.json"
REGION = "us-east-1"
SERVICES = ("sts", "iam", "logs", "bedrock", "bedrock-agent", "bedrock-runtime", "bedrock-agent-runtime")
PAID = ("bedrock-runtime", "bedrock-agent-runtime")
FOUNDATION = "anthropic.claude-haiku-4-5-20251001-v1:0"
MODEL = f"us.{FOUNDATION}"
MODEL_REGIONS = ("us-east-1", "us-east-2", "us-west-2")      # where the us. profile processes

GROUP = "semana23-bedrock-checks"
LOG_STREAM = "aws/bedrock/modelinvocations"
LOG_ROLE = "semana23-bedrock-logging"
FLOW_ROLE = "semana23-bedrock-flow"
FLOW = "semana23-message-router"
POLICY = "only-this"

CAP_USD = 0.20
USD_IN, USD_OUT = 1.10 / 1e6, 5.50 / 1e6                     # Haiku 4.5, us. profile (semana-19/costos/precios.json)
USD_TRANSITION = 0.035 / 1000                                # aws.amazon.com/bedrock/pricing, read on 2026-12-28
STREAMS, STREAM_MAX_TOKENS = 10, 500
CUT_AFTER = 5                                                # the last stream is closed after this many deltas
FLOW_MAX_TOKENS, FLOW_CALLS, MAX_TRANSITIONS = 200, 2, 10    # per execution
MARKER = "pallet KX-0417"
Clients = dict[str, Any]
Sleep = Callable[[float], None]

MESSAGES = (("complaint", "The scanner arrived broken and nobody answers my calls."),
            ("order", "Please send 40 boxes of label rolls to the north warehouse."),
            ("complaint", "My delivery is two weeks late and I want a refund."),
            ("order", "I would like to buy 12 hand trucks, model B."),
            ("order", "Add 300 pallets to our monthly purchase."))
FACTS = " ".join(f"Rack {n:02} holds {n * 7 % 90 + 10} units of part P-{n * 31 % 997:03}, counted by shift {n % 3 + 1}."
                 for n in range(1, 61))


class Refused(Exception):
    """The account is not in the expected state; nothing was changed."""


class OverBudget(Exception):
    """The next call could cross the cap."""


class Budget:
    def __init__(self, cap_usd: float):
        self._cap, self._reserved = cap_usd, 0.0

    def reserve(self, usd: float) -> None:
        if round(self._reserved + usd - self._cap, 9) > 0:
            raise OverBudget(f"{self._reserved + usd:.4f} USD would cross the cap of {self._cap:.2f}")
        self._reserved += usd


def redact(value: object) -> str:
    """The result is committed to a public repository: no ARN, email or account ID."""
    text = re.sub(r"arn:aws[^\s\"',]*", "<arn>", str(value))
    return re.sub(r"\d{12}", "<account>", re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "<email>", text))[:400]


# ---------- what is sent ----------

def stream_prompt(number: int) -> str:
    return (f"Inventory notes of an invented warehouse, sheet {number}, {MARKER if number == 1 else 'no pallet'}.\n{FACTS}\n"
            "Write a report of about 300 words on which racks to restock first and why.")


def _prompt_node(name: str, text: str, max_tokens: int = FLOW_MAX_TOKENS) -> dict[str, Any]:
    inline = {"modelId": MODEL, "templateType": "TEXT", "inferenceConfiguration": {"text": {"maxTokens": max_tokens, "temperature": 0}},
              "templateConfiguration": {"text": {"text": text, "inputVariables": [{"name": "message"}]}}}
    return {"name": name, "type": "Prompt", "configuration": {"prompt": {"sourceConfiguration": {"inline": inline}}},
            "inputs": [{"name": "message", "type": "String", "expression": "$.data"}],
            "outputs": [{"name": "modelCompletion", "type": "String"}]}


def _data(source: str, output: str, target: str, target_input: str) -> dict[str, Any]:
    return {"type": "Data", "name": f"{source}To{target}".replace("_", ""), "source": source, "target": target,
            "configuration": {"data": {"sourceOutput": output, "targetInput": target_input}}}


def _branch(name: str, condition: str, instruction: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The nodes and connections of one branch: its prompt, its output, and the condition that leads to it."""
    nodes = [_prompt_node(name, f"{instruction} Two sentences at most.\n\nMessage: {{{{message}}}}"),
             {"name": f"{name}_output", "type": "Output", "configuration": {"output": {}},
              "inputs": [{"name": "document", "type": "String", "expression": "$.data"}]}]
    connections = [_data("Start", "document", name, "message"), _data(name, "modelCompletion", f"{name}_output", "document"),
                   {"type": "Conditional", "name": f"RouteTo{name}", "source": "Route", "target": name,
                    "configuration": {"conditional": {"condition": condition}}}]
    return nodes, connections


def flow_definition() -> dict[str, Any]:
    complaint_nodes, complaint_links = _branch("complaint", "is_complaint", "Apologize to this customer and offer a next step.")
    order_nodes, order_links = _branch("order", "default", "Confirm this order to the customer.")
    nodes = [{"name": "Start", "type": "Input", "configuration": {"input": {}}, "outputs": [{"name": "document", "type": "String"}]},
             _prompt_node("Classify", "Answer with one lowercase word and nothing else, complaint or order.\n\nMessage: {{message}}", 10),
             {"name": "Route", "type": "Condition", "inputs": [{"name": "category", "type": "String", "expression": "$.data"}],
              "configuration": {"condition": {"conditions": [{"name": "is_complaint", "expression": 'category == "complaint"'},
                                                             {"name": "default"}]}}}]
    links = [_data("Start", "document", "Classify", "message"), _data("Classify", "modelCompletion", "Route", "category")]
    return {"nodes": nodes + complaint_nodes + order_nodes, "connections": links + complaint_links + order_links}


def call_bound(characters: int, max_tokens: int) -> float:
    return characters / 2 * USD_IN + max_tokens * USD_OUT


def flow_bound(message: str) -> float:
    return FLOW_CALLS * call_bound(len(message) + 400, FLOW_MAX_TOKENS) + MAX_TRANSITIONS * USD_TRANSITION


def worst_case() -> float:
    return (sum(call_bound(len(stream_prompt(n)), STREAM_MAX_TOKENS) for n in range(1, STREAMS + 1))
            + sum(flow_bound(message) for _, message in MESSAGES))


# ---------- setup ----------

def _create_role(aws: Clients, name: str, account: str, source: str, actions: list[str], resources: list[str]) -> str:
    trust = {"Effect": "Allow", "Principal": {"Service": "bedrock.amazonaws.com"}, "Action": "sts:AssumeRole",
             "Condition": {"StringEquals": {"aws:SourceAccount": account},
                           "ArnLike": {"aws:SourceArn": f"arn:aws:bedrock:{REGION}:{account}:{source}"}}}
    arn = aws["iam"].create_role(RoleName=name, AssumeRolePolicyDocument=json.dumps({"Version": "2012-10-17", "Statement": [trust]}),
                                 Tags=[{"Key": "proyecto", "Value": "semana23"}])["Role"]["Arn"]
    allow = {"Effect": "Allow", "Action": actions, "Resource": resources}
    aws["iam"].put_role_policy(RoleName=name, PolicyName=POLICY,
                               PolicyDocument=json.dumps({"Version": "2012-10-17", "Statement": [allow]}))
    return arn


def create_roles(aws: Clients, account: str) -> tuple[str, str]:
    log_arn = f"arn:aws:logs:{REGION}:{account}:log-group:{GROUP}:log-stream:{LOG_STREAM}"
    models = [f"arn:aws:bedrock:{region}::foundation-model/{FOUNDATION}" for region in MODEL_REGIONS]
    profile = f"arn:aws:bedrock:{REGION}:{account}:inference-profile/{MODEL}"
    return (_create_role(aws, LOG_ROLE, account, "*", ["logs:CreateLogStream", "logs:PutLogEvents"], [log_arn]),
            _create_role(aws, FLOW_ROLE, account, "flow/*", ["bedrock:InvokeModel", "bedrock:GetInferenceProfile"], [profile, *models]))


def turn_logging_on(aws: Clients, role: str, sleep: Sleep) -> None:
    aws["logs"].create_log_group(logGroupName=GROUP)
    aws["logs"].put_retention_policy(logGroupName=GROUP, retentionInDays=1)
    settings = {"cloudWatchConfig": {"logGroupName": GROUP, "roleArn": role}, "textDataDeliveryEnabled": True,
                "imageDataDeliveryEnabled": False, "embeddingDataDeliveryEnabled": False}
    for remaining in reversed(range(12)):
        try:
            aws["bedrock"].put_model_invocation_logging_configuration(loggingConfig=settings)
            break
        except ClientError as error:                         # a new role takes some seconds to be usable
            if error.response["Error"]["Code"] != "ValidationException" or not remaining:
                raise
            sleep(5)
    sleep(30)


# ---------- the three checks ----------

def _read_stream(events: Any, started: float, clock: Callable[[], float], cut_after: int | None) -> dict[str, Any]:
    first, deltas, usage = None, 0, {}
    for event in events:
        usage = event.get("metadata", {}).get("usage", usage)
        if "text" not in event.get("contentBlockDelta", {}).get("delta", {}):
            continue
        deltas += 1
        first = first or clock()
        if deltas == cut_after:
            events.close()
            return {"deltas_read": deltas}
    return {"first_text_s": round((first or clock()) - started, 3), "total_s": round(clock() - started, 3),
            "tokens_in": usage["inputTokens"], "tokens_out": usage["outputTokens"]}


def run_streams(aws: Clients, budget: Budget, clock: Callable[[], float]) -> tuple[list[dict[str, Any]], dict[str, Any], str]:
    """The whole streams, the one cut on purpose, and that one's request ID. The time starts before the request is sent."""
    whole: list[dict[str, Any]] = []
    for number in range(1, STREAMS + 1):
        prompt = stream_prompt(number)
        budget.reserve(call_bound(len(prompt), STREAM_MAX_TOKENS))
        started = clock()
        reply = aws["bedrock-runtime"].converse_stream(
            modelId=MODEL, messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": STREAM_MAX_TOKENS})
        whole.append(_read_stream(reply["stream"], started, clock, CUT_AFTER if number == STREAMS else None))
    return whole[:-1], whole[-1], reply["ResponseMetadata"]["RequestId"]


def create_flow(aws: Clients, role: str, sleep: Sleep) -> tuple[str, str]:
    agent = aws["bedrock-agent"]
    flow = agent.create_flow(name=FLOW, executionRoleArn=role, definition=flow_definition())["id"]
    agent.prepare_flow(flowIdentifier=flow)
    for _ in range(24):
        if (status := agent.get_flow(flowIdentifier=flow)["status"]) != "Preparing":
            break
        sleep(5)
    if status != "Prepared":
        raise RuntimeError(f"the flow is {status}")
    version = agent.create_flow_version(flowIdentifier=flow)["version"]
    return flow, agent.create_flow_alias(name="live", flowIdentifier=flow, routingConfiguration=[{"flowVersion": version}])["id"]


def run_flow(aws: Clients, budget: Budget, flow: str, alias: str) -> list[dict[str, Any]]:
    runs = []
    for expected, message in MESSAGES:
        budget.reserve(flow_bound(message))
        reply = aws["bedrock-agent-runtime"].invoke_flow(
            flowIdentifier=flow, flowAliasIdentifier=alias, enableTrace=True,
            inputs=[{"nodeName": "Start", "nodeOutputName": "document", "content": {"document": message}}])
        events = list(reply["responseStream"])
        outputs = [e["flowOutputEvent"]["nodeName"] for e in events if "flowOutputEvent" in e]
        traced = {t["nodeName"] for e in events for t in e.get("flowTraceEvent", {}).get("trace", {}).values() if "nodeName" in t}
        runs.append({"expected": expected, "branch": outputs[0].removesuffix("_output") if outputs else None,
                     "nodes_traced": len(traced)})
    return runs


def _query(aws: Clients, text: str, since: int, sleep: Sleep) -> list[dict[str, str]]:
    query = aws["logs"].start_query(logGroupName=GROUP, startTime=since, endTime=int(time.time()) + 60, queryString=text)["queryId"]
    for _ in range(30):
        reply = aws["logs"].get_query_results(queryId=query)
        if reply["status"] not in ("Scheduled", "Running"):
            break
        sleep(2)
    return [{cell["field"]: cell["value"] for cell in row} for row in reply["results"]]


def read_logs(aws: Clients, since: int, expected: int, sleep: Sleep) -> tuple[list[dict[str, str]], dict[str, int]]:
    """The logged model calls, once all of them have arrived or five minutes have passed, and a summary of the search. A
    record without its request ID and tokens is not one of the calls: it is only counted."""
    for _ in range(20):
        rows = _query(aws, "fields operation, requestId, input.inputTokenCount as tokens_in, output.outputTokenCount as tokens_out"
                           " | limit 100", since, sleep)
        calls = [row for row in rows if {"requestId", "tokens_in", "tokens_out"}.issubset(row)]
        if len(calls) >= expected:
            break
        sleep(15)
    found = _query(aws, f"filter @message like /{MARKER}/ | stats count(*) as found", since, sleep)
    return calls, {"records": len(calls), "expected": expected, "other_records": len(rows) - len(calls),
                   "search_hits": int(found[0]["found"]) if found else 0}


# ---------- cleanup ----------

def _our_flows(aws: Clients) -> list[str]:
    return [f["id"] for f in aws["bedrock-agent"].list_flows(maxResults=100)["flowSummaries"] if f["name"] == FLOW]


def _logging_is_ours(aws: Clients) -> bool:
    current = aws["bedrock"].get_model_invocation_logging_configuration().get("loggingConfig") or {}
    return current.get("cloudWatchConfig", {}).get("logGroupName") == GROUP


def _turn_logging_off(aws: Clients) -> None:
    if _logging_is_ours(aws):
        aws["bedrock"].delete_model_invocation_logging_configuration()


def _delete_flows(aws: Clients) -> None:
    agent = aws["bedrock-agent"]
    for flow in _our_flows(aws):
        for alias in agent.list_flow_aliases(flowIdentifier=flow)["flowAliasSummaries"]:
            if alias["id"] != "TSTALIASID":                  # the built-in test alias goes away with the flow
                agent.delete_flow_alias(flowIdentifier=flow, aliasIdentifier=alias["id"])
        for version in agent.list_flow_versions(flowIdentifier=flow)["flowVersionSummaries"]:
            if version["version"] != "DRAFT":
                agent.delete_flow_version(flowIdentifier=flow, flowVersion=version["version"])
        agent.delete_flow(flowIdentifier=flow)


def cleanup(aws: Clients) -> list[str]:
    """Delete what the script creates, each piece on its own. Returns the errors; a piece that is not there is not one."""
    steps: list[Callable[[], Any]] = [lambda: _turn_logging_off(aws), lambda: _delete_flows(aws),
                                      lambda: aws["logs"].delete_log_group(logGroupName=GROUP)]
    for role in (LOG_ROLE, FLOW_ROLE):
        steps += [lambda role=role: aws["iam"].delete_role_policy(RoleName=role, PolicyName=POLICY),
                  lambda role=role: aws["iam"].delete_role(RoleName=role)]
    errors = []
    for step in steps:
        try:
            step()
        except Exception as error:  # noqa: BLE001 - one failed deletion must not stop the others
            code = getattr(error, "response", {}).get("Error", {}).get("Code")
            if code not in ("ResourceNotFoundException", "NoSuchEntity"):
                errors.append(redact(error))
    return errors


def _role_exists(aws: Clients, role: str) -> bool:
    try:
        aws["iam"].get_role(RoleName=role)
        return True
    except ClientError as error:
        if error.response["Error"]["Code"] == "NoSuchEntity":
            return False
        raise


def leftovers(aws: Clients) -> list[str]:
    groups = aws["logs"].describe_log_groups(logGroupNamePrefix=GROUP)["logGroups"]
    return ([f"log group {GROUP}"] * any(g["logGroupName"] == GROUP for g in groups)
            + [f"role {role}" for role in (LOG_ROLE, FLOW_ROLE) if _role_exists(aws, role)]
            + [f"flow {FLOW}" for _ in _our_flows(aws)] + ["invocation logging"] * _logging_is_ours(aws))


# ---------- the run ----------

def _check_account(aws: Clients) -> str:
    if left := leftovers(aws):
        raise Refused(f"an earlier run left {', '.join(left)}: use --clean first")
    if aws["bedrock"].get_model_invocation_logging_configuration().get("loggingConfig"):
        raise Refused("model invocation logging is already on in this account: this script will not touch it")
    return aws["sts"].get_caller_identity()["Account"]


def _cost(rows: list[dict[str, str]], runs: list[dict[str, Any]]) -> dict[str, float | None]:
    model = sum(int(r["tokens_in"]) * USD_IN + int(r["tokens_out"]) * USD_OUT for r in rows)
    return {"model": round(model, 6) if rows else None, "flow_transitions_at_most": round(len(runs) * MAX_TRANSITIONS * USD_TRANSITION, 6)}


def _measure(aws: Clients, account: str, budget: Budget, clock: Callable[[], float], sleep: Sleep, result: dict[str, Any]) -> None:
    """Fill `result` step by step, so an error keeps what was already measured."""
    since = int(time.time()) - 60
    log_role, flow_role = create_roles(aws, account)
    turn_logging_on(aws, log_role, sleep)
    result["streams"], result["cut"], cut_id = run_streams(aws, budget, clock)
    flow, alias = create_flow(aws, flow_role, sleep)
    result["flow"] = run_flow(aws, budget, flow, alias)
    rows, result["logging"] = read_logs(aws, since, STREAMS + FLOW_CALLS * len(MESSAGES), sleep)
    result["cost_usd"] = _cost(rows, result["flow"])
    for row in rows:
        if row["requestId"] == cut_id:
            result["cut"] |= {"tokens_in": int(row["tokens_in"]), "tokens_out": int(row["tokens_out"])}


def run(aws: Clients, clock: Callable[[], float] = time.monotonic, sleep: Sleep | None = None, cap_usd: float = CAP_USD) -> dict[str, Any]:
    account = _check_account(aws)
    result: dict[str, Any] = {"date": time.strftime("%Y-%m-%d"), "model": MODEL, "cap_usd": cap_usd, "error": None}
    try:
        _measure(aws, account, Budget(cap_usd), clock, sleep or time.sleep, result)
    except (Exception, KeyboardInterrupt) as error:  # noqa: BLE001 - reported in the result; the cleanup must run
        result["error"] = redact(f"{type(error).__name__}: {error}")
    finally:
        result["cleanup_errors"] = cleanup(aws)
        try:
            result["left"] = leftovers(aws)
        except Exception as error:  # noqa: BLE001 - an expired session must not lose what was measured
            result["left"] = [f"not verified, {redact(error)}"]
    return result


def connect(profile: str) -> Clients:
    session = boto3.Session(profile_name=profile, region_name=REGION)
    once = Config(retries={"total_max_attempts": 1}, read_timeout=120)
    return {name: session.client(name, config=once if name in PAID else Config()) for name in SERVICES}


def _show(result: dict[str, Any]) -> None:
    print(json.dumps({k: v for k, v in result.items() if k != "streams"}, indent=2))
    if streams := result.get("streams"):
        first, total = (statistics.median(s[key] for s in streams) for key in ("first_text_s", "total_s"))
        print(f"{len(streams)} whole streams: first text at {first:.2f} s, whole answer at {total:.2f} s (medians)")
    print("Nothing is left in the account." if not result["left"] else f"LEFT IN THE ACCOUNT: {', '.join(result['left'])}. Use --clean")


def _clean(aws: Clients) -> int:
    errors, left = cleanup(aws), leftovers(aws)
    print("\n".join(errors + [f"LEFT IN THE ACCOUNT: {', '.join(left)}" if left else "Nothing is left in the account."]))
    return 1 if left else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Three small live checks on Amazon Bedrock.")
    parser.add_argument("--yes", action="store_true", help="run them (paid)")
    parser.add_argument("--clean", action="store_true", help="only delete what an interrupted run left")
    parser.add_argument("--profile", default="manuel-admin", help="AWS profile")
    args = parser.parse_args(argv)
    if args.clean:
        return _clean(connect(args.profile))
    print(f"{STREAMS} streamed answers and {len(MESSAGES)} flow runs. Worst case {worst_case():.4f} USD; cap {CAP_USD:.2f} USD.")
    if not args.yes:
        print("Nothing was run. Add --yes to run it.")
        return 0
    try:
        result = run(connect(args.profile))
    except Refused as reason:
        print(f"Refused: {reason}")
        return 1
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    _show(result)
    return 1 if result["error"] or result["left"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
