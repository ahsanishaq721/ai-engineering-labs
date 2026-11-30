# ai-engineering-labs

[![ci](https://github.com/ahsanishaq721/ai-engineering-labs/actions/workflows/ci.yml/badge.svg)](https://github.com/ahsanishaq721/ai-engineering-labs/actions/workflows/ci.yml)

Small, tested Python labs about the code around an LLM API: retries and validation first, then tool calling and agents. They're for anyone wiring a model into a real app. Each lab answers one question and has tests that prove the answer. Right now CI runs 15 offline tests: 13 for lab 01 and 2 that check the test setup itself.

**Status (30 Nov 2026):** lab 01 is done. The other labs are not started. A lab counts as done only when its "done when" line below is true and its tests pass in CI.

## Labs

| Lab | Question it answers | Done when | Status |
|---|---|---|---|
| 00 embeddings | Where does keyword search fail, and where does cosine similarity fail too? | Runs from this README in a fresh environment; 3 written observations | planned |
| 01 llm_client | Does a typed client survive timeouts, 429s and bad JSON? | Tests for timeout, 429, invalid JSON, missing field and wrong type; retries only on retryable errors; key only from the environment | done: 13 offline tests and two examples to run by hand; the live API test passed once, on 13 Nov 2026 (claude-haiku-5-5, real call) |
| 02 tool_calling | Are tool arguments validated before anything runs? | Invalid or malicious arguments are rejected before execution; 5+ tests | planned |
| 03 agentic_patterns | When does an agent beat a plain workflow, and when not? | Four patterns, each with tests and a "when NOT to use" note | planned |
| 04 langgraph_approval | Can a rejected approval provably stop the external call? | A test shows the call never runs after a rejection | planned |
| 05 mcp_readonly | What keeps a read-only MCP server safe? | Read-only tools only, tested, threat notes in its README | planned |

## Run it

```bash
uv sync
uv run pytest            # no network and no API key needed
uv run ruff check .
uv run ruff format --check .
```

Python 3.12, managed by [uv](https://docs.astral.sh/uv/).

## Try lab 01 by hand

Both scripts use a fake model, so they need no key and cost nothing.

```bash
uv run python examples/try_lab01.py   # a good answer; edit ANSWER to break it
uv run python examples/try_retry.py   # two failures, then success
```

In `try_lab01.py`, an answer that is not JSON and an answer with the wrong shape both end in `LLMOutputError`, with different messages. In `try_retry.py`, set `FAIL_TIMES = 3` to watch the client give up, or set `ERROR = TransportError` to see a failure that is not retried.

The client is synchronous. Its retry loop is only meant for calls with no side effects, so don't wrap it around anything that sends or charges.

## What has not been run or built

- The live API test ran once, on 13 Nov 2026, and not since. CI never runs it.
- The client hasn't been used in a production app.
- There's no async version, and the backoff doesn't read the `retry-after` header on a 429.

## Rules this repo follows

1. **No network in default tests.** Tests get a socket guard (`tests/conftest.py`); the LLM client is injected, so a fake client can raise a timeout, return a 429, bad JSON or a wrong type. CI costs nothing and never needs a key.
2. Real-API tests carry `@pytest.mark.live` and run only when asked: `uv run pytest -m live`.
3. Keys come from environment variables only. `.env` is git-ignored; `.env.example` holds a fake value.
4. `ruff` and `pytest` both run in CI. A red build is fixed before the next feature.
5. Public functions have type hints; Pydantic is used for anything that crosses a boundary (model output, tool arguments, API payloads).

## Layout

```
src/ai_engineering_labs/   the library code the labs share
tests/                     default tests (offline) and the socket guard
examples/                  small scripts to run by hand
notes/                     short written notes, one file per topic
.github/workflows/ci.yml   ruff + pytest on every push
```

## License

MIT, see [LICENSE](LICENSE).
