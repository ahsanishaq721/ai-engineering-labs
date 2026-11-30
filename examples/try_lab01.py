"""Try lab 01 by hand with a fake model: no API key, no network, no cost.

Run: uv run python examples/try_lab01.py
Then change ANSWER and run it again.
"""

from pydantic import BaseModel

from ai_engineering_labs.llm_client import LLMClient, LLMOutputError


class Ticket(BaseModel):
    """The shape we want back, much like a Kotlin data class."""

    title: str
    priority: int


# What the fake model says. Try "urgent" instead of 1, first with quotes and then without.
ANSWER = '{"title": "Printer is broken", "priority": 1}'


class FakeModel:
    def complete(self, prompt: str, *, timeout: float) -> str:
        return ANSWER


client = LLMClient(FakeModel())

try:
    ticket = client.complete_json("Make a ticket: the printer is broken", Ticket)
    print("Got it:", ticket.title, "| priority:", ticket.priority)
except LLMOutputError as error:
    print("Bad answer:", error)
