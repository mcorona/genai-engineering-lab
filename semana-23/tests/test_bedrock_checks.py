"""Activity 7's script, offline: every request is checked against AWS's own API definitions, and nothing is left behind."""
import json

import bedrock_checks as B
import botocore.session
import pytest
from botocore import xform_name
from botocore.exceptions import ClientError
from botocore.validate import ParamValidator

ACCOUNT = "1" * 12
SESSION = botocore.session.get_session()


def error(code, message="no"):
    return ClientError({"Error": {"Code": code, "Message": message}}, "Operation")


class Service:
    """A client double: it refuses a request that the real API model would refuse, and answers from `replies`."""

    def __init__(self, world, name):
        self._world, self._name = world, name
        model = SESSION.get_service_model(name)
        self._operations = {xform_name(op): model.operation_model(op) for op in model.operation_names}

    def __getattr__(self, method):
        operation = self._operations[method]

        def call(**params):
            report = ParamValidator().validate(params, operation.input_shape)
            assert not report.has_errors(), f"{method}: {report.generate_report()}"
            self._world.calls.append((method, params))
            return self._world.reply(method, params)
        return call


class World:
    """An account in memory: what the script creates exists until the script deletes it."""

    def __init__(self):
        self.calls, self.groups, self.roles, self.flows, self.logging = [], set(), {}, {}, None
        self.fail, self.records, self.next_id = {}, [], 0
        self.stream_failure = None
        self.clients = {name: Service(self, name) for name in B.SERVICES}

    def names(self):
        return [name for name, _ in self.calls]

    def reply(self, method, params):
        if self.fail.get(method):
            raise self.fail[method].pop(0)
        return getattr(self, f"on_{method}", lambda _: {})(params)

    def _log(self, operation, tokens_in, tokens_out):
        self.next_id += 1
        self.records.append((operation, f"r{self.next_id}", tokens_in, tokens_out))
        return {"RequestId": f"r{self.next_id}"}

    def on_get_caller_identity(self, _):
        return {"Account": ACCOUNT}

    def on_get_model_invocation_logging_configuration(self, _):
        return {"loggingConfig": self.logging} if self.logging else {}

    def on_put_model_invocation_logging_configuration(self, params):
        self.logging = params["loggingConfig"]

    def on_delete_model_invocation_logging_configuration(self, _):
        self.logging = None

    def on_create_log_group(self, params):
        self.groups.add(params["logGroupName"])

    def on_delete_log_group(self, params):
        if params["logGroupName"] not in self.groups:
            raise error("ResourceNotFoundException")
        self.groups.remove(params["logGroupName"])

    def on_describe_log_groups(self, params):
        return {"logGroups": [{"logGroupName": g} for g in sorted(self.groups) if g.startswith(params["logGroupNamePrefix"])]}

    def on_create_role(self, params):
        self.roles[params["RoleName"]] = params
        return {"Role": {"Arn": f"arn:aws:iam::{ACCOUNT}:role/{params['RoleName']}"}}

    def on_get_role(self, params):
        if params["RoleName"] not in self.roles:
            raise error("NoSuchEntity")
        return {"Role": {}}

    def on_delete_role(self, params):
        self.on_get_role(params)
        del self.roles[params["RoleName"]]

    def on_delete_role_policy(self, params):
        self.on_get_role(params)

    def on_create_flow(self, params):
        self.flows["FLOW000001"] = params["name"]
        return {"id": "FLOW000001"}

    def on_get_flow(self, _):
        return {"status": "Prepared"}

    def on_create_flow_version(self, _):
        return {"version": "1"}

    def on_create_flow_alias(self, _):
        return {"id": "ALIAS00001"}

    def on_list_flows(self, _):
        return {"flowSummaries": [{"id": i, "name": n} for i, n in self.flows.items()]}

    def on_list_flow_aliases(self, _):
        return {"flowAliasSummaries": [{"id": "TSTALIASID"}, {"id": "ALIAS00001"}]}

    def on_list_flow_versions(self, _):
        return {"flowVersionSummaries": [{"version": "DRAFT"}, {"version": "1"}]}

    def on_delete_flow(self, params):
        del self.flows[params["flowIdentifier"]]

    def on_converse_stream(self, _):
        if self.stream_failure:
            raise self.stream_failure
        meta = self._log("ConverseStream", 900, 400)
        events = [{"contentBlockDelta": {"contentBlockIndex": 0, "delta": {"text": "word "}}} for _ in range(20)]
        events.append({"metadata": {"usage": {"inputTokens": 900, "outputTokens": 400, "totalTokens": 1300}}})
        return {"ResponseMetadata": meta, "stream": Stream([{"messageStart": {"role": "assistant"}}, *events])}

    def on_invoke_flow(self, params):
        text = params["inputs"][0]["content"]["document"]
        branch = "complaint" if "broken" in text or "late" in text else "order"
        self._log("Converse", 60, 5)
        self._log("Converse", 80, 100)
        trace = [{"flowTraceEvent": {"trace": {"nodeOutputTrace": {"nodeName": n}}}} for n in ("Start", "Classify", "Route")]
        return {"responseStream": [*trace, {"flowOutputEvent": {"nodeName": f"{branch}_output", "content": {"document": "x"}}},
                                   {"flowCompletionEvent": {"completionReason": "SUCCESS"}}]}

    def on_start_query(self, params):
        return {"queryId": "search" if "filter" in params["queryString"] else "all"}

    def on_get_query_results(self, params):
        if params["queryId"] == "search":
            return {"status": "Complete", "results": [[{"field": "found", "value": "1"}]]}
        names = ("operation", "requestId", "tokens_in", "tokens_out")
        return {"status": "Complete", "results": [[{"field": n, "value": str(v)} for n, v in zip(names, r)] for r in self.records]}


class Stream(list):
    closed = False

    def close(self):
        self.closed = True


class Clock:
    now = 0.0

    def __call__(self):
        self.now += 0.5
        return self.now


@pytest.fixture
def world():
    return World()


def run(world, **options):
    return B.run(world.clients, clock=Clock(), sleep=lambda _: None, **options)


# ---------- the whole run ----------

def test_a_run_measures_the_three_checks_and_leaves_nothing(world):
    result = run(world)
    assert len(result["streams"]) == 9 and all(s["first_text_s"] < s["total_s"] for s in result["streams"])
    assert result["cut"] == {"deltas_read": 5, "tokens_in": 900, "tokens_out": 400}
    assert [r["branch"] for r in result["flow"]] == [r["expected"] for r in result["flow"]]
    assert {r["branch"] for r in result["flow"]} == {"complaint", "order"}
    assert result["logging"] == {"records": 20, "expected": 20, "other_records": 0, "search_hits": 1}
    assert result["error"] is None and result["left"] == [] and result["cleanup_errors"] == []
    assert (world.groups, world.roles, world.flows, world.logging) == (set(), {}, {}, None)


def test_the_cost_comes_from_the_logged_tokens(world):
    tokens_in, tokens_out = 10 * 900 + 5 * 140, 10 * 400 + 5 * 105
    expected = (tokens_in * 1.10 + tokens_out * 5.50) / 1e6
    assert run(world)["cost_usd"]["model"] == pytest.approx(expected, abs=1e-6)


def test_the_result_has_no_account_id(world):
    world.fail["create_flow"] = [error("ValidationException", f"arn:aws:iam::{ACCOUNT}:role/x")]
    result = run(world)
    assert "<arn>" in result["error"] and ACCOUNT not in json.dumps(result)


# ---------- it stops, and still cleans up ----------

def test_an_existing_logging_setup_is_never_touched(world):
    world.logging = {"cloudWatchConfig": {"logGroupName": "somebody-elses", "roleArn": "arn:aws:iam::x:role/their-role"}}
    with pytest.raises(B.Refused, match="already on"):
        run(world)
    assert world.logging["cloudWatchConfig"]["logGroupName"] == "somebody-elses"
    assert not any(name.startswith(("put_", "create_", "delete_")) for name in world.names())


def test_leftovers_of_an_earlier_run_stop_a_new_one(world):
    world.groups.add(B.GROUP)
    with pytest.raises(B.Refused, match="--clean"):
        run(world)
    assert world.groups == {B.GROUP}


@pytest.mark.parametrize("step", ["put_role_policy", "put_retention_policy", "create_flow", "invoke_flow", "start_query"])
def test_a_failure_in_any_step_still_deletes_everything(world, step):
    world.fail[step] = [error("AccessDeniedException")]
    result = run(world)
    assert "AccessDeniedException" in result["error"] and result["left"] == []
    assert (world.groups, world.roles, world.flows, world.logging) == (set(), {}, {}, None)


def test_ctrl_c_deletes_everything_too(world):
    world.stream_failure = KeyboardInterrupt()
    result = run(world)
    assert "KeyboardInterrupt" in result["error"] and result["left"] == [] and world.logging is None


def test_one_failed_deletion_does_not_stop_the_others_and_is_reported(world):
    world.fail["delete_log_group"] = [error("ThrottlingException")]
    result = run(world)
    assert result["left"] == [f"log group {B.GROUP}"]
    assert any("ThrottlingException" in e for e in result["cleanup_errors"])
    assert world.roles == {} and world.logging is None
    assert B.cleanup(world.clients) == [] and B.leftovers(world.clients) == []


def test_cleaning_an_empty_account_is_not_an_error_and_spares_what_is_not_ours(world):
    world.groups.add("semana23-other")
    world.flows["OTHER00001"] = "another-flow"
    world.logging = {"cloudWatchConfig": {"logGroupName": "somebody-elses", "roleArn": "arn:aws:iam::x:role/their-role"}}
    assert B.cleanup(world.clients) == []
    assert world.flows and world.logging and world.groups == {"semana23-other"}


def test_logging_waits_for_the_new_role(world):
    world.fail["put_model_invocation_logging_configuration"] = [error("ValidationException")] * 3
    assert run(world)["error"] is None
    world.fail["put_model_invocation_logging_configuration"] = [error("AccessDeniedException")]
    assert "AccessDeniedException" in run(world)["error"]


def test_records_that_never_arrive_are_reported_not_assumed(world):
    world.on_get_query_results = lambda _: {"status": "Complete", "results": []}
    result = run(world)
    assert result["logging"]["records"] == 0 and result["cost_usd"]["model"] is None


# ---------- money ----------

def test_the_worst_case_of_the_whole_run_fits_the_cap():
    assert B.worst_case() < B.CAP_USD == 0.20


def test_the_budget_refuses_the_call_that_would_cross_the_cap():
    budget = B.Budget(cap_usd=0.01)
    budget.reserve(0.006)
    budget.reserve(0.004)
    with pytest.raises(B.OverBudget):
        budget.reserve(0.0001)


def test_the_run_stops_before_the_first_call_over_the_cap(world):
    result = run(world, cap_usd=0.004)
    assert "OverBudget" in result["error"] and "converse_stream" not in world.names() and result["left"] == []


def test_every_answer_has_its_token_limit(world):
    run(world)
    limits = [p["inferenceConfig"]["maxTokens"] for name, p in world.calls if name == "converse_stream"]
    assert limits == [B.STREAM_MAX_TOKENS] * 10
    prompts = [n["configuration"]["prompt"]["sourceConfiguration"]["inline"] for n in B.flow_definition()["nodes"]
               if n["type"] == "Prompt"]
    assert len(prompts) == 3 and all(p["inferenceConfiguration"]["text"]["maxTokens"] <= B.FLOW_MAX_TOKENS for p in prompts)


# ---------- least privilege ----------

def test_the_roles_reach_one_log_stream_and_one_model_and_only_this_account_uses_them(world):
    run(world)
    trusts = [json.loads(p["AssumeRolePolicyDocument"]) for name, p in world.calls if name == "create_role"]
    assert len(trusts) == 2
    for trust in trusts:
        (statement,) = trust["Statement"]
        assert statement["Principal"] == {"Service": "bedrock.amazonaws.com"}
        assert statement["Condition"]["StringEquals"] == {"aws:SourceAccount": ACCOUNT}
        assert statement["Condition"]["ArnLike"]["aws:SourceArn"].startswith(f"arn:aws:bedrock:us-east-1:{ACCOUNT}:")
    policies = [json.loads(p["PolicyDocument"]) for name, p in world.calls if name == "put_role_policy"]
    actions = {a for policy in policies for s in policy["Statement"] for a in s["Action"]}
    assert actions == {"logs:CreateLogStream", "logs:PutLogEvents", "bedrock:InvokeModel", "bedrock:GetInferenceProfile"}
    resources = [r for policy in policies for s in policy["Statement"] for r in s["Resource"]]
    assert all("*" not in r and ("haiku-4-5" in r or B.GROUP in r) for r in resources)


def test_the_flow_connects_nodes_that_exist():
    definition = B.flow_definition()
    names = {n["name"] for n in definition["nodes"]}
    assert all({c["source"], c["target"]} <= names for c in definition["connections"])
    conditions = next(n for n in definition["nodes"] if n["type"] == "Condition")["configuration"]["condition"]["conditions"]
    used = {c["configuration"]["conditional"]["condition"] for c in definition["connections"] if c["type"] == "Conditional"}
    assert used == {c["name"] for c in conditions}


# ---------- the command ----------

def test_without_yes_nothing_reaches_aws(monkeypatch, capsys):
    monkeypatch.setattr(B, "connect", lambda _: pytest.fail("it connected"))
    assert B.main([]) == 0
    assert "Nothing was run" in capsys.readouterr().out


def test_yes_saves_the_result_and_the_exit_code_tells_the_truth(world, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(B, "connect", lambda _: world.clients)
    monkeypatch.setattr(B, "OUTPUT", tmp_path / "live_checks.json")
    monkeypatch.setattr(B.time, "sleep", lambda _: None)
    assert B.main(["--yes"]) == 0
    assert json.loads(B.OUTPUT.read_text())["left"] == []
    world.fail["create_flow"] = [error("ValidationException")]
    assert B.main(["--yes"]) == 1
    world.logging = {"cloudWatchConfig": {"logGroupName": "somebody-elses", "roleArn": "arn:aws:iam::x:role/their-role"}}
    assert B.main(["--yes"]) == 1 and "already on" in capsys.readouterr().out


def test_clean_reports_what_is_left(world, monkeypatch, capsys):
    monkeypatch.setattr(B, "connect", lambda _: world.clients)
    world.groups.add(B.GROUP)
    world.fail["delete_log_group"] = [error("ThrottlingException")]
    assert B.main(["--clean"]) == 1 and B.GROUP in capsys.readouterr().out
    assert B.main(["--clean"]) == 0 and "Nothing is left" in capsys.readouterr().out


def test_the_model_calls_are_never_retried_by_the_sdk(monkeypatch):
    made = {}

    class Session:
        def __init__(self, **options):
            made["session"] = options

        def client(self, name, config):
            made[name] = config
    monkeypatch.setattr(B.boto3, "Session", Session)
    B.connect("someone")
    assert made["session"] == {"profile_name": "someone", "region_name": "us-east-1"}
    assert all(made[name].retries == {"total_max_attempts": 1} for name in ("bedrock-runtime", "bedrock-agent-runtime"))
    assert set(B.SERVICES) < set(made)


def test_the_time_to_the_first_text_includes_opening_the_stream(world):
    clock = Clock()
    slow = world.on_converse_stream

    def opening(params):
        clock.now += 7
        return slow(params)
    world.on_converse_stream = opening
    result = B.run(world.clients, clock=clock, sleep=lambda _: None)
    assert all(s["first_text_s"] > 7 for s in result["streams"])


def test_an_expired_session_at_the_end_keeps_the_result_and_says_that_nothing_was_verified(world):
    def expire(_):
        world.fail["describe_log_groups"] = [error("ExpiredTokenException")]
        raise error("ExpiredTokenException")
    world.on_start_query = expire
    result = run(world)
    assert len(result["streams"]) == 9
    assert len(result["left"]) == 1 and result["left"][0].startswith("not verified")


# ---------- the details that money, privacy and the cleanup depend on ----------

def params_of(world, method):
    return [params for name, params in world.calls if name == method]


def test_the_bounds_by_hand():
    assert B.call_bound(2000, 500) == pytest.approx(1000 * 1.10e-6 + 500 * 5.50e-6)
    assert B.flow_bound("x" * 100) == pytest.approx(2 * (250 * 1.10e-6 + 200 * 5.50e-6) + 10 * 0.035 / 1000)
    streams = [B.call_bound(len(B.stream_prompt(n)), 500) for n in range(1, 11)]
    assert B.worst_case() == pytest.approx(sum(streams) + sum(B.flow_bound(m) for _, m in B.MESSAGES))


def test_the_transitions_are_charged_at_most_ten_per_run(world):
    assert run(world)["cost_usd"]["flow_transitions_at_most"] == pytest.approx(5 * 10 * 0.035 / 1000)


def test_the_prompts_are_invented_and_only_the_first_holds_the_searched_text(world):
    run(world)
    sent = [p["messages"][0]["content"][0]["text"] for p in params_of(world, "converse_stream")]
    assert [B.MARKER in text for text in sent] == [True] + [False] * 9
    assert "Rack 01 holds 17 units of part P-031, counted by shift 2." in sent[0] and "Rack 60 " in sent[0]


def test_the_classifier_is_deterministic_and_short():
    classify = next(n for n in B.flow_definition()["nodes"] if n["name"] == "Classify")
    inline = classify["configuration"]["prompt"]["sourceConfiguration"]["inline"]
    assert inline["inferenceConfiguration"]["text"] == {"maxTokens": 10, "temperature": 0}


def test_only_text_is_logged_and_for_one_day(world):
    run(world)
    settings = params_of(world, "put_model_invocation_logging_configuration")[0]["loggingConfig"]
    assert [settings[f"{kind}DataDeliveryEnabled"] for kind in ("text", "image", "embedding")] == [True, False, False]
    assert params_of(world, "put_retention_policy") == [{"logGroupName": B.GROUP, "retentionInDays": 1}]


def test_the_role_wait_gives_up(world):
    world.fail["put_model_invocation_logging_configuration"] = [error("ValidationException")] * 12
    assert "ValidationException" in run(world)["error"]
    assert len(params_of(world, "put_model_invocation_logging_configuration")) == 12


def test_the_times_of_a_stream_by_hand():
    ticks = iter([3.0, 9.0])
    text = {"contentBlockDelta": {"delta": {"text": "a"}}}
    usage = {"metadata": {"usage": {"inputTokens": 1, "outputTokens": 2}}}
    assert B._read_stream(Stream([text, text, usage]), 1.0, lambda: next(ticks), None) == {
        "first_text_s": 2.0, "total_s": 8.0, "tokens_in": 1, "tokens_out": 2}


def test_the_cut_stream_is_closed_after_five_texts():
    text = {"contentBlockDelta": {"delta": {"text": "a"}}}
    stream = Stream([{"messageStart": {}}, *[text] * 5, "never read"])
    assert B._read_stream(stream, 0.0, Clock(), 5) == {"deltas_read": 5} and stream.closed


def test_the_flow_is_used_only_once_it_is_ready(world):
    states = iter(["Preparing", "Preparing", "Prepared"])
    world.on_get_flow = lambda _: {"status": next(states)}
    assert run(world)["error"] is None and world.names().count("get_flow") == 3
    world.on_get_flow = lambda _: {"status": "Failed"}
    result = run(world)
    assert "the flow is Failed" in result["error"] and result["left"] == []


def test_the_flow_is_traced(world):
    assert all(r["nodes_traced"] == 3 for r in run(world)["flow"])
    assert all(p["enableTrace"] for p in params_of(world, "invoke_flow"))


def test_the_logs_are_asked_again_only_until_every_record_is_there(world):
    run(world)
    assert world.names().count("start_query") == 2
    for query in params_of(world, "start_query"):
        assert 110 <= query["endTime"] - query["startTime"] <= 130


def test_a_search_with_no_hits_is_zero(world):
    answer = world.on_get_query_results
    world.on_get_query_results = lambda p: {"status": "Complete", "results": []} if p["queryId"] == "search" else answer(p)
    assert run(world)["logging"]["search_hits"] == 0


def test_the_flow_goes_away_in_order_and_its_built_in_parts_are_left_to_aws(world):
    run(world)
    assert [p["aliasIdentifier"] for p in params_of(world, "delete_flow_alias")] == ["ALIAS00001"]
    assert [p["flowVersion"] for p in params_of(world, "delete_flow_version")] == ["1"]
    order = [n for n in world.names() if n.startswith("delete_flow")]
    assert order == ["delete_flow_alias", "delete_flow_version", "delete_flow"]


def test_every_kind_of_leftover_is_named(world):
    world.groups.add(B.GROUP)
    world.roles = {B.LOG_ROLE: {}, B.FLOW_ROLE: {}}
    world.flows["FLOW000001"] = B.FLOW
    world.logging = {"cloudWatchConfig": {"logGroupName": B.GROUP, "roleArn": "arn:aws:iam::x:role/our-role"}}
    assert B.leftovers(world.clients) == [f"log group {B.GROUP}", f"role {B.LOG_ROLE}", f"role {B.FLOW_ROLE}",
                                          f"flow {B.FLOW}", "invocation logging"]
    world.fail["get_role"] = [error("AccessDenied")]
    with pytest.raises(ClientError):
        B.leftovers(world.clients)


def test_what_is_shown_at_the_end(world, capsys):
    result = run(world)
    B._show(result)
    shown = capsys.readouterr().out
    assert "9 whole streams" in shown and "Nothing is left" in shown and '"streams"' not in shown and '"flow"' in shown
    B._show({"left": ["role x"], "error": "early"})
    assert "LEFT IN THE ACCOUNT: role x. Use --clean" in capsys.readouterr().out


class Timed:
    """A stream whose events arrive one second apart."""

    def __init__(self, *events):
        self.now, self.closed, self._events = 0.0, False, events

    def __iter__(self):
        for event in self._events:
            self.now += 1
            yield event

    def close(self):
        self.closed = True


def test_a_stream_is_timed_by_its_arrivals_and_cut_at_the_exact_text():
    text = {"contentBlockDelta": {"delta": {"text": "a"}}}
    usage = {"metadata": {"usage": {"inputTokens": 1, "outputTokens": 2}}}
    whole = Timed({"messageStart": {}}, text, text, text, usage)
    assert B._read_stream(whole, 0.0, lambda: whole.now, None) == {
        "first_text_s": 2.0, "total_s": 5.0, "tokens_in": 1, "tokens_out": 2}
    cut = Timed(*[text] * 9)
    assert B._read_stream(cut, 0.0, lambda: cut.now, 5) == {"deltas_read": 5} and cut.closed and cut.now == 5


def test_the_refusal_names_the_amount_and_the_cap():
    with pytest.raises(B.OverBudget, match=r"^0\.3000 USD would cross the cap of 0\.20$"):
        budget = B.Budget(cap_usd=0.20)
        budget.reserve(0.1)
        budget.reserve(0.2)


def test_a_record_that_is_not_a_model_call_is_counted_apart(world):
    """The live run of 2026-12-28 found 21 records for 20 calls, and at least one had no tokens: the script stopped there."""
    whole = world.on_get_query_results

    def with_an_extra_record(params):
        reply = whole(params)
        if params["queryId"] == "all":
            reply["results"].insert(0, [{"field": "operation", "value": "Other"}])
        return reply
    world.on_get_query_results = with_an_extra_record
    result = run(world)
    assert result["error"] is None and result["cut"]["tokens_out"] == 400
    assert result["logging"] == {"records": 20, "expected": 20, "other_records": 1, "search_hits": 1}


def test_an_error_never_names_who_ran_it():
    who = "arn:aws:sts::" + ACCOUNT + ":assumed-role/Admin/some.one@" + "example.com"
    assert B.redact(f"User: {who} is not authorized") == "User: <arn> is not authorized"
    assert B.redact("some.one@" + "example.com, account " + ACCOUNT) == "<email>, account <account>"
