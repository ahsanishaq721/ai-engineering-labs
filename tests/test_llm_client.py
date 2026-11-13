"""Lab 01 tests. A scripted fake transport plays every failure; no network, no key, no waiting."""

from __future__ import annotations

import os

import anthropic
import httpx2
import pytest
from pydantic import BaseModel

from ai_engineering_labs.anthropic_transport import AnthropicTransport, translate_error
from ai_engineering_labs.llm_client import (
    LLMCallError,
    LLMClient,
    LLMOutputError,
    RetryableTransportError,
    TransportError,
)


class Ticket(BaseModel):
    title: str
    priority: int


class ScriptedTransport:
    """Plays a list of outcomes in order: a string is an answer, an exception is raised."""

    def __init__(self, *outcomes: str | Exception) -> None:
        self._outcomes = list(outcomes)
        self.timeouts: list[float] = []

    @property
    def calls(self) -> int:
        return len(self.timeouts)

    def complete(self, prompt: str, *, timeout: float) -> str:
        self.timeouts.append(timeout)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


GOOD = '{"title": "Printer on fire", "priority": 1}'


def make_client(transport: ScriptedTransport, sleeps: list[float], **kwargs: float) -> LLMClient:
    return LLMClient(transport, sleep=sleeps.append, **kwargs)


def test_success_returns_a_typed_object_and_passes_the_timeout() -> None:
    transport = ScriptedTransport(f"```json\n{GOOD}\n```")  # models like to add a fence
    sleeps: list[float] = []

    result = make_client(transport, sleeps, timeout=12.5).complete_json("go", Ticket)

    assert result == Ticket(title="Printer on fire", priority=1)
    assert transport.timeouts == [12.5]
    assert sleeps == []


def test_timeout_then_429_are_retried_with_growing_waits_until_it_works() -> None:
    transport = ScriptedTransport(
        RetryableTransportError("timeout"), RetryableTransportError("429"), GOOD
    )
    sleeps: list[float] = []

    result = make_client(transport, sleeps).complete_json("go", Ticket)

    assert result.priority == 1
    assert transport.calls == 3
    assert sleeps == [1.0, 2.0]  # waits before attempt 2 and 3, not after the last one


def test_giving_up_after_max_attempts_raises_llm_call_error() -> None:
    transport = ScriptedTransport(*[RetryableTransportError("429")] * 3)
    sleeps: list[float] = []

    with pytest.raises(LLMCallError) as caught:
        make_client(transport, sleeps, max_attempts=3).complete_json("go", Ticket)

    assert caught.value.attempts == 3
    assert transport.calls == 3
    assert len(sleeps) == 2  # no pointless sleep after the final failure


def test_a_non_retryable_error_is_not_retried() -> None:
    transport = ScriptedTransport(TransportError("401 bad key"), GOOD)  # GOOD must stay unused
    sleeps: list[float] = []

    with pytest.raises(LLMCallError) as caught:
        make_client(transport, sleeps).complete_json("go", Ticket)

    assert caught.value.attempts == 1
    assert transport.calls == 1
    assert sleeps == []


def test_invalid_json_raises_llm_output_error_and_is_not_retried() -> None:
    transport = ScriptedTransport("Sure! Here is your ticket: printer on fire", GOOD)
    sleeps: list[float] = []

    with pytest.raises(LLMOutputError) as caught:
        make_client(transport, sleeps).complete_json("go", Ticket)

    assert "not valid JSON" in str(caught.value)
    assert caught.value.raw.startswith("Sure!")  # the caller can still see what the model said
    assert transport.calls == 1


@pytest.mark.parametrize(
    "answer",
    [
        '{"title": "Printer on fire"}',  # missing field
        '{"title": "Printer on fire", "priority": "urgent"}',  # wrong type
        '["not", "an", "object"]',  # valid JSON, wrong shape
    ],
)
def test_json_that_breaks_the_schema_raises_llm_output_error(answer: str) -> None:
    transport = ScriptedTransport(answer)

    with pytest.raises(LLMOutputError, match="does not match Ticket"):
        make_client(transport, []).complete_json("go", Ticket)


def _status_error(cls: type[anthropic.APIStatusError], status: int) -> anthropic.APIStatusError:
    request = httpx2.Request("POST", "https://example.invalid/v1/messages")
    return cls("boom", response=httpx2.Response(status, request=request), body=None)


@pytest.mark.parametrize(
    ("sdk_error", "retryable"),
    [
        (anthropic.APITimeoutError(httpx2.Request("POST", "https://example.invalid")), True),
        (_status_error(anthropic.RateLimitError, 429), True),
        (_status_error(anthropic.InternalServerError, 500), True),
        (_status_error(anthropic.AuthenticationError, 401), False),
        (_status_error(anthropic.BadRequestError, 400), False),
    ],
)
def test_sdk_errors_are_mapped_to_retryable_or_not(
    sdk_error: anthropic.APIError, retryable: bool
) -> None:
    assert isinstance(translate_error(sdk_error), RetryableTransportError) is retryable


@pytest.mark.live
@pytest.mark.skipif(not os.environ.get("ANTHROPIC_API_KEY"), reason="needs ANTHROPIC_API_KEY")
def test_real_api_returns_a_valid_ticket() -> None:
    client = LLMClient(AnthropicTransport())
    result = client.complete_json(
        'Reply with only JSON like {"title": "...", "priority": 1}. Ticket: printer is on fire.',
        Ticket,
    )
    assert result.title
