"""Lab B (exam skills 1.2.2, 1.2.3, 2.4.2 to 2.4.4 and 2.5.1): one entry point for model calls that degrades on purpose.

The model comes from validated configuration (AWS AppConfig in production), so changing it needs no code change. A call is
retried with exponential backoff and jitter, then a circuit breaker sends traffic to the fallback. The client is injected:
here it is a fake, on AWS it would wrap Converse and ConverseStream. Nothing in this file calls a network.

A stream is retried only until its first delta. After that the user has read part of an answer, so a failure is reported:
continuing with another model would join two answers into one that neither model gave.

The breaker's state lives in this process. Lambda functions running side by side would each have their own, so a shared one needs a
store such as DynamoDB.
"""
from __future__ import annotations

import itertools
import json
import random
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, fields
from typing import Any, Protocol, TypeVar

APPROVED_MODELS = ("haiku", "nova-lite", "sonnet")
LIMITS = {"max_attempts": (1, 5), "breaker_threshold": (1, 20), "breaker_cooldown_s": (1, 600)}
BASE_WAIT_S = 0.5
MAX_WAIT_S = 2.0
T = TypeVar("T")


class BadConfig(ValueError):
    """The configuration was refused; the caller keeps the one it has."""


class Retryable(Exception):
    """The same request may work later."""


class Throttled(Retryable):
    """ThrottlingException."""


class Unavailable(Retryable):
    """ServiceUnavailableException, or a model timeout."""


class InvalidRequest(Exception):
    """ValidationException: it fails the same way every time and on every model."""


class AllModelsFailed(Exception):
    """Neither the primary model nor the fallback answered."""


class StreamInterrupted(Exception):
    """The model failed after part of its answer was delivered."""


class Client(Protocol):
    def invoke(self, model: str, prompt: str) -> str: ...
    def stream(self, model: str, prompt: str) -> Iterator[str]: ...


@dataclass(frozen=True)
class Config:
    primary: str
    fallback: str
    max_attempts: int
    breaker_threshold: int
    breaker_cooldown_s: int


@dataclass(frozen=True)
class Answer:
    model: str
    text: str
    degraded: bool


def _check_limits(raw: dict[str, Any]) -> None:
    for key, (low, high) in LIMITS.items():
        if type(raw[key]) is not int or not low <= raw[key] <= high:        # type(): True is an int for isinstance
            raise BadConfig(f"{key} must be a whole number from {low} to {high}")


def load_config(text: str) -> Config:
    """Parse and check a configuration document. An unknown key is refused: it may be a misspelled limit."""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as error:
        raise BadConfig("not JSON") from error
    expected = {f.name for f in fields(Config)}
    if not isinstance(raw, dict) or set(raw) != expected:
        raise BadConfig(f"the keys must be exactly {sorted(expected)}")
    for role in ("primary", "fallback"):
        if raw[role] not in APPROVED_MODELS:
            raise BadConfig(f"{role} is not an approved model")
    if raw["primary"] == raw["fallback"]:
        raise BadConfig("primary and fallback must differ")
    _check_limits(raw)
    return Config(**raw)


class CircuitBreaker:
    """Closed, it lets every call through. After `threshold` failures in a row it opens, and then lets one trial through
    per cooldown until a call succeeds."""

    def __init__(self, threshold: int, cooldown_s: float, clock: Callable[[], float]):
        self._threshold, self._cooldown_s, self._clock = threshold, cooldown_s, clock
        self._failures = 0
        self._blocked_until = 0.0

    def allow(self) -> bool:
        if self._failures < self._threshold:
            return True
        if self._clock() < self._blocked_until:
            return False
        self._blocked_until = self._clock() + self._cooldown_s
        return True

    def success(self) -> None:
        self._failures = 0

    def failure(self) -> None:
        self._failures += 1
        self._blocked_until = self._clock() + self._cooldown_s


class Gateway:
    def __init__(self, config: Config, client: Client, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep, jitter: Callable[[], float] = random.random):
        self._config, self._client, self._sleep, self._jitter = config, client, sleep, jitter
        self._breakers = {model: CircuitBreaker(config.breaker_threshold, config.breaker_cooldown_s, clock)
                          for model in (config.primary, config.fallback)}

    def _with_retries(self, model: str, call: Callable[[str], T]) -> T:
        breaker = self._breakers[model]
        for attempt in range(self._config.max_attempts):
            if not breaker.allow():
                break
            if attempt:
                self._sleep(self._jitter() * min(MAX_WAIT_S, BASE_WAIT_S * 2 ** (attempt - 1)))
            try:
                return call(model)
            except Retryable:
                breaker.failure()
        raise Unavailable(model)

    def _first_model_that_answers(self, call: Callable[[str], T]) -> tuple[str, T]:
        for model in self._breakers:
            try:
                return model, self._with_retries(model, call)
            except Unavailable:
                continue
        raise AllModelsFailed(", ".join(self._breakers))

    def invoke(self, prompt: str) -> Answer:
        model, text = self._first_model_that_answers(lambda name: self._client.invoke(name, prompt))
        self._breakers[model].success()
        return Answer(model, text, degraded=model != self._config.primary)

    def stream(self, prompt: str) -> Iterator[str]:
        def start(model: str) -> tuple[list[str], Iterator[str]]:
            deltas = iter(self._client.stream(model, prompt))
            return list(itertools.islice(deltas, 1)), deltas

        model, (first, rest) = self._first_model_that_answers(start)
        yield from first
        try:
            yield from rest
        except Retryable as error:
            self._breakers[model].failure()
            raise StreamInterrupted(f"{model} stopped in the middle of its answer") from error
        self._breakers[model].success()         # only a whole answer counts: a model that always breaks halfway is down
