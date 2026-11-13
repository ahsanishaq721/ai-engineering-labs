"""Lab 01: a typed LLM client that survives timeouts, 429s and bad JSON.

The idea in one sentence: the *transport* talks to the network (and can fail in known ways), the
*client* decides what to do about each failure, and the answer always comes back as a validated
Pydantic object or as a clear error. Nothing in between.

    prompt --> LLMClient --> Transport (real API, or a fake in tests) --> raw text
                  |                                                         |
                  |  retry only transient failures (timeout, 429, 5xx)      |
                  v                                                         v
          validated Pydantic object  <--- parse JSON + check schema <-------+

Failure contract (what a caller can rely on):
    * Success                      -> an instance of the schema you asked for.
    * Transport kept failing       -> LLMCallError (after max_attempts, or at once if the
                                      error is not retryable).
    * Model answered, but the text
      is not valid JSON / does not
      match the schema             -> LLMOutputError. This is NOT retried here: the call itself
                                      worked, and a blind retry would only pay for another guess.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


# --- Errors the transport may raise -------------------------------------------------------------
class TransportError(Exception):
    """The call failed and retrying will not help (bad key, bad request, unknown error)."""


class RetryableTransportError(TransportError):
    """The call failed in a way that often passes on the next try (timeout, 429, 5xx)."""


# --- Errors the client raises to its caller -----------------------------------------------------
class LLMCallError(Exception):
    """The model could not be reached. `attempts` says how many tries were made."""

    def __init__(self, message: str, *, attempts: int) -> None:
        super().__init__(message)
        self.attempts = attempts


class LLMOutputError(Exception):
    """The model answered, but not in the shape we asked for. `raw` keeps what it said."""

    def __init__(self, message: str, *, raw: str) -> None:
        super().__init__(message)
        self.raw = raw


class Transport(Protocol):
    """Anything that can turn a prompt into text. The real one calls an API; tests pass a fake."""

    def complete(self, prompt: str, *, timeout: float) -> str: ...


_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)


def _strip_fence(text: str) -> str:
    """Models often wrap JSON in a ```json fence. Remove it; leave everything else alone."""
    text = text.strip()
    match = _FENCE.match(text)
    return match.group(1) if match else text


class LLMClient:
    """Ask a model for JSON and get back a validated object.

    Retrying is safe here because a completion call has no side effects: asking twice cannot
    charge a card or send an email twice (it only costs tokens). Do not reuse this retry loop
    around calls that change something outside the model (Lab 02 deals with that).
    """

    def __init__(
        self,
        transport: Transport,
        *,
        timeout: float = 30.0,
        max_attempts: int = 3,
        backoff_base: float = 1.0,
        backoff_cap: float = 8.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self._transport = transport
        self._timeout = timeout
        self._max_attempts = max_attempts
        self._backoff_base = backoff_base
        self._backoff_cap = backoff_cap
        self._sleep = sleep  # injected so tests do not really wait

    def complete_json(self, prompt: str, schema: type[T]) -> T:
        raw = self._call_with_retry(prompt)
        return self._parse(raw, schema)

    def _call_with_retry(self, prompt: str) -> str:
        last: Exception | None = None
        for attempt in range(1, self._max_attempts + 1):
            try:
                return self._transport.complete(prompt, timeout=self._timeout)
            except RetryableTransportError as exc:
                last = exc
                if attempt < self._max_attempts:
                    self._sleep(min(self._backoff_cap, self._backoff_base * 2 ** (attempt - 1)))
            except TransportError as exc:
                # Not retryable (e.g. wrong key): trying again would fail the same way.
                raise LLMCallError(f"call failed, not retryable: {exc}", attempts=attempt) from exc
        raise LLMCallError(
            f"call still failing after {self._max_attempts} attempts: {last}",
            attempts=self._max_attempts,
        ) from last

    @staticmethod
    def _parse(raw: str, schema: type[T]) -> T:
        text = _strip_fence(raw)
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMOutputError(f"answer is not valid JSON: {exc.msg}", raw=raw) from exc
        try:
            return schema.model_validate(data)
        except ValidationError as exc:
            raise LLMOutputError(
                f"answer does not match {schema.__name__}: {exc.error_count()} problem(s)",
                raw=raw,
            ) from exc
