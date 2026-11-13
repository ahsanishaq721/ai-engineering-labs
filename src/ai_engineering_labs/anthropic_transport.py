"""The real transport: calls the Anthropic Messages API.

Only this file knows about the SDK. The key comes from the ANTHROPIC_API_KEY environment variable
(the SDK reads it itself); it is never passed around or written in code.

`max_retries=0` is deliberate: the SDK retries on its own by default, and two retry layers on top
of each other would multiply the attempts. LLMClient owns retrying, so the SDK must not.
"""

from __future__ import annotations

import anthropic

from ai_engineering_labs.llm_client import RetryableTransportError, TransportError

DEFAULT_MODEL = "claude-haiku-5-5"


def translate_error(exc: anthropic.APIError) -> TransportError:
    """Map an SDK error to our two kinds: retryable (timeout, connection, 429, 5xx) or not."""
    if isinstance(exc, anthropic.APITimeoutError | anthropic.APIConnectionError):
        return RetryableTransportError(f"network problem: {exc}")
    if isinstance(exc, anthropic.APIStatusError):
        if exc.status_code == 429 or exc.status_code >= 500:
            return RetryableTransportError(f"HTTP {exc.status_code}: {exc.message}")
        return TransportError(f"HTTP {exc.status_code}: {exc.message}")
    return TransportError(str(exc))


class AnthropicTransport:
    def __init__(
        self,
        *,
        model: str = DEFAULT_MODEL,
        max_tokens: int = 1024,
        client: anthropic.Anthropic | None = None,
    ) -> None:
        self._model = model
        self._max_tokens = max_tokens
        self._client = client or anthropic.Anthropic(max_retries=0)

    def complete(self, prompt: str, *, timeout: float) -> str:
        try:
            message = self._client.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                messages=[{"role": "user", "content": prompt}],
                timeout=timeout,
            )
        except anthropic.APIError as exc:
            raise translate_error(exc) from exc
        return "".join(block.text for block in message.content if block.type == "text")
