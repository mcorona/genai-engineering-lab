"""Lab B: a model gateway that degrades on purpose and never mixes two models' text in one answer."""
import json

import pytest
from model_gateway import (AllModelsFailed, Answer, BadConfig, CircuitBreaker, Gateway, InvalidRequest, StreamInterrupted,
                           Throttled, Unavailable, load_config)

GOOD = {"primary": "haiku", "fallback": "nova-lite", "max_attempts": 3, "breaker_threshold": 3, "breaker_cooldown_s": 30}


def config(**changes):
    return load_config(json.dumps({**GOOD, **changes}))


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


class Client:
    """Each model has a script: a text or a list of deltas is an answer, an exception is raised where it stands."""

    def __init__(self, **scripts):
        self.scripts = {name.replace("_", "-"): list(steps) for name, steps in scripts.items()}
        self.calls = []

    def _next(self, model):
        self.calls.append(model)
        step = self.scripts[model].pop(0)
        if isinstance(step, Exception):
            raise step
        return step

    def invoke(self, model, prompt):
        return self._next(model)

    def stream(self, model, prompt):
        for delta in self._next(model):
            if isinstance(delta, Exception):
                raise delta
            yield delta


def gateway(client, clock=None, sleeps=None, **changes):
    return Gateway(config(**changes), client, clock=clock or Clock(), jitter=lambda: 1.0,
                   sleep=(sleeps if sleeps is not None else []).append)


# ---------- configuration ----------

@pytest.mark.parametrize("change, reason", [
    ({"primary": "gpt-unknown"}, "not an approved model"),
    ({"fallback": ["nova-lite"]}, "not an approved model"),
    ({"fallback": "haiku"}, "must differ"),
    ({"max_attempts": 0}, "max_attempts"),
    ({"max_attempts": 6}, "max_attempts"),
    ({"max_attempts": True}, "max_attempts"),
    ({"max_attempts": "3"}, "max_attempts"),
    ({"breaker_threshold": 0}, "breaker_threshold"),
    ({"breaker_cooldown_s": 0}, "breaker_cooldown_s"),
    ({"endpoint": "https://example.com"}, "keys"),
])
def test_a_bad_configuration_is_refused(change, reason):
    with pytest.raises(BadConfig, match=reason):
        config(**change)


@pytest.mark.parametrize("text", ["{", "[]", "null", "{}"])
def test_what_is_not_a_complete_object_is_refused(text):
    with pytest.raises(BadConfig):
        load_config(text)


def test_the_limits_themselves_are_accepted():
    assert config(max_attempts=5, breaker_threshold=1, breaker_cooldown_s=1).max_attempts == 5
    assert config(max_attempts=1, breaker_threshold=20, breaker_cooldown_s=600).max_attempts == 1


def test_the_model_changes_by_configuration_alone():
    client = Client(nova_lite=["hello"])
    assert gateway(client, primary="nova-lite", fallback="haiku").invoke("hi").model == "nova-lite"


# ---------- retries and fallback ----------

def test_the_first_answer_is_returned_as_it_is():
    assert gateway(Client(haiku=["hello"])).invoke("hi") == Answer("haiku", "hello", degraded=False)


def test_throttling_is_retried_with_exponential_backoff():
    sleeps = []
    answer = gateway(Client(haiku=[Throttled(), Throttled(), "hello"]), sleeps=sleeps).invoke("hi")
    assert answer.model == "haiku" and sleeps == [0.5, 1.0]


def test_the_wait_is_capped_and_jittered():
    sleeps = []
    client = Client(haiku=[Throttled()] * 5, nova_lite=["ok"])
    Gateway(config(max_attempts=5, breaker_threshold=20), client, clock=Clock(), sleep=sleeps.append,
            jitter=lambda: 0.5).invoke("hi")
    assert sleeps == [0.25, 0.5, 1.0, 1.0]          # half of 0.5, 1, 2 and the 2-second cap; none after the last attempt


def test_the_fallback_answers_and_says_so():
    client = Client(haiku=[Unavailable()] * 3, nova_lite=["short answer"])
    assert gateway(client).invoke("hi") == Answer("nova-lite", "short answer", degraded=True)


def test_an_invalid_request_is_not_retried_nor_sent_to_the_fallback():
    client = Client(haiku=[InvalidRequest("too long")])
    with pytest.raises(InvalidRequest):
        gateway(client).invoke("hi")
    assert client.calls == ["haiku"]


def test_when_both_fail_the_caller_gets_an_error_not_an_empty_answer():
    client = Client(haiku=[Unavailable()] * 3, nova_lite=[Throttled()] * 3)
    with pytest.raises(AllModelsFailed):
        gateway(client).invoke("hi")
    assert client.calls == ["haiku"] * 3 + ["nova-lite"] * 3


# ---------- circuit breaker ----------

def test_an_open_circuit_skips_the_primary_until_the_cooldown():
    clock = Clock()
    client = Client(haiku=[Unavailable()] * 3 + ["back"], nova_lite=["one", "two"])
    gate = gateway(client, clock=clock)
    gate.invoke("a")
    clock.now = 29.9
    assert gate.invoke("b").text == "two"
    assert client.calls.count("haiku") == 3
    clock.now = 30.0
    assert gate.invoke("c") == Answer("haiku", "back", degraded=False)


def test_a_failed_trial_opens_the_circuit_again_after_one_call():
    clock = Clock()
    client = Client(haiku=[Unavailable()] * 4, nova_lite=["one", "two", "three"])
    gate = gateway(client, clock=clock)
    gate.invoke("a")
    clock.now = 30.0
    gate.invoke("b")
    clock.now = 59.9
    gate.invoke("c")
    assert client.calls.count("haiku") == 4


def test_a_success_clears_the_count():
    breaker = CircuitBreaker(threshold=2, cooldown_s=30, clock=Clock())
    breaker.failure()
    breaker.success()
    breaker.failure()
    assert breaker.allow()
    breaker.failure()
    assert not breaker.allow()


def test_only_one_trial_is_let_through():
    clock = Clock()
    breaker = CircuitBreaker(threshold=1, cooldown_s=30, clock=clock)
    breaker.failure()
    clock.now = 30.0
    assert [breaker.allow(), breaker.allow()] == [True, False]
    clock.now = 60.0                                 # a trial that never reported back does not block the model for good
    assert breaker.allow()


# ---------- streaming ----------

def test_the_stream_delivers_the_deltas_in_order():
    assert list(gateway(Client(haiku=[["Hel", "lo"]])).stream("hi")) == ["Hel", "lo"]


def test_an_empty_stream_is_an_empty_answer():
    assert list(gateway(Client(haiku=[[]])).stream("hi")) == []


def test_a_failure_before_the_first_delta_falls_back_unseen():
    client = Client(haiku=[Throttled(), [Unavailable()], Throttled()], nova_lite=[["All ", "good"]])
    assert list(gateway(client).stream("hi")) == ["All ", "good"]


def test_a_failure_after_the_first_delta_is_reported_never_continued_by_another_model():
    client = Client(haiku=[["The total is ", Unavailable()]], nova_lite=[["42"]])
    received = []
    with pytest.raises(StreamInterrupted, match="haiku"):
        for delta in gateway(client).stream("hi"):
            received.append(delta)
    assert received == ["The total is "] and client.calls == ["haiku"]


def test_broken_streams_open_the_circuit_too():
    client = Client(haiku=[["a", Unavailable()]], nova_lite=["plain"])
    gate = gateway(client, breaker_threshold=1)
    with pytest.raises(StreamInterrupted):
        list(gate.stream("hi"))
    assert gate.invoke("hi").model == "nova-lite"


def test_a_model_that_always_breaks_halfway_opens_the_circuit():
    client = Client(haiku=[["a", Unavailable()]] * 3, nova_lite=[["whole"]])
    gate = gateway(client)
    for _ in range(3):
        with pytest.raises(StreamInterrupted):
            list(gate.stream("hi"))
    assert list(gate.stream("hi")) == ["whole"]


def test_a_complete_stream_clears_the_count():
    client = Client(haiku=[["a", Unavailable()], ["fine"], ["a", Unavailable()], ["still primary"]])
    gate = gateway(client, breaker_threshold=2)
    for expected in (None, ["fine"], None, ["still primary"]):
        if expected is None:
            with pytest.raises(StreamInterrupted):
                list(gate.stream("hi"))
        else:
            assert list(gate.stream("hi")) == expected


def test_no_wait_once_the_circuit_opens():
    sleeps = []
    gateway(Client(haiku=[Unavailable()], nova_lite=["ok"]), sleeps=sleeps, breaker_threshold=1).invoke("hi")
    assert sleeps == []
