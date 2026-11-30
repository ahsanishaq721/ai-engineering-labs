"""Watch the retry with a fake model that fails a few times before it answers.

Run: uv run python examples/try_retry.py
Then change FAIL_TIMES or ERROR and run it again.
"""

from pydantic import BaseModel

from ai_engineering_labs.llm_client import (
    LLMCallError,
    LLMClient,
    RetryableTransportError,
    TransportError,
)


class Ticket(BaseModel):
    title: str
    priority: int


# How many calls fail first. With 3 the client gives up.
FAIL_TIMES = 2
# RetryableTransportError acts like a busy server. TransportError acts like a wrong key.
ERROR: type[TransportError] = RetryableTransportError


class FlakyModel:
    def __init__(self) -> None:
        self.calls = 0

    def complete(self, prompt: str, *, timeout: float) -> str:
        self.calls += 1
        print("Attempt", self.calls)
        if self.calls <= FAIL_TIMES:
            raise ERROR("simulated failure")
        return '{"title": "Printer is broken", "priority": 1}'


client = LLMClient(FlakyModel())

try:
    ticket = client.complete_json("Make a ticket", Ticket)
    print("Got it:", ticket.title)
except LLMCallError as error:
    print("Gave up:", error)
