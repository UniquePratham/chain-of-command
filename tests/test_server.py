"""Tests for the MCP server surface.

The submission rules require a public endpoint that opens with no login, no key
and no token, and every tool must work for anyone who connects. These tests
drive the tools through the server's own registry, the same path an external
client uses.
"""

from __future__ import annotations

import asyncio
import json

import pytest

from coc.server import build_server
from coc.store import RunStore


@pytest.fixture
def server_and_store():
    store = RunStore(":memory:")
    return build_server(store), store


async def call(server, name: str, **kwargs):
    """Invoke a tool the way an external MCP client does, and return its payload."""
    result = await server.call_tool(name, kwargs)
    if getattr(result, "is_error", None):
        raise RuntimeError(_text_of(result))
    return json.loads(_text_of(result))


def _text_of(result) -> str:
    for block in result.content:
        text = getattr(block, "text", None)
        if text is not None:
            return text
    raise AssertionError("tool returned no text content")


async def wait_done(server, task_id: str, tries: int = 300) -> dict:
    for _ in range(tries):
        status = await call(server, "get_task_status", task_id=task_id)
        if status["status"] in ("completed", "failed"):
            return status
        await asyncio.sleep(0.02)
    raise AssertionError(f"task {task_id} did not finish")


# ---------------------------------------------------------------- discovery
@pytest.mark.asyncio
async def test_brief_tool_names_are_registered(server_and_store):
    """The pack names these five; all must exist."""
    server, _ = server_and_store
    names = {t.name for t in await server.list_tools()}
    assert {
        "run_task",
        "get_task_status",
        "get_task_result",
        "get_task_trace",
        "run_single_agent",
    } <= names


@pytest.mark.asyncio
async def test_supporting_tools_are_registered(server_and_store):
    server, _ = server_and_store
    names = {t.name for t in await server.list_tools()}
    assert {
        "get_task_evidence",
        "compare_with_baseline",
        "cancel_task",
        "reset_demo_data",
        "list_tasks",
        "health",
        "list_model_profiles",
        "list_tools_available",
    } <= names


@pytest.mark.asyncio
async def test_health_reports_ok(server_and_store):
    server, _ = server_and_store
    payload = await call(server, "health")
    assert payload["ok"] is True
    assert payload["service"] == "chain-of-command"


@pytest.mark.asyncio
async def test_profiles_never_expose_a_key(server_and_store):
    server, _ = server_and_store
    payload = await call(server, "list_model_profiles")
    blob = json.dumps(payload)
    assert "sk-" not in blob
    assert "api_key" not in blob.lower()
    assert payload["profiles"]


# ---------------------------------------------------------------- round trip
@pytest.mark.asyncio
async def test_full_round_trip(server_and_store):
    server, _ = server_and_store
    started = await call(
        server, "run_task", prompt="Compare two caching strategies", profile="mock",
        use_tools=False,
    )
    task_id = started["task_id"]
    assert task_id

    status = await wait_done(server, task_id)
    assert status["status"] == "completed"

    result = await call(server, "get_task_result", task_id=task_id)
    assert result["answer"]
    assert result["claims"]


@pytest.mark.asyncio
async def test_trace_shows_agents_and_reviews(server_and_store):
    server, _ = server_and_store
    started = await call(
        server, "run_task", prompt="Quantify a cache", profile="mock", use_tools=False
    )
    task_id = started["task_id"]
    await wait_done(server, task_id)

    trace = await call(server, "get_task_trace", task_id=task_id)
    assert trace["agents"], "trace must name the agents that did work"
    assert trace["metrics"]["agents_created"] >= 1
    assert isinstance(trace["reviews"], list)


@pytest.mark.asyncio
async def test_evidence_can_be_fetched_for_a_claim(server_and_store):
    server, _ = server_and_store
    started = await call(
        server, "run_task", prompt="Quantify a cache improvement", profile="mock",
        use_tools=False,
    )
    task_id = started["task_id"]
    await wait_done(server, task_id)

    result = await call(server, "get_task_result", task_id=task_id)
    claim_id = result["claims"][0]["claim_id"]
    evidence = await call(server, "get_task_evidence", task_id=task_id, claim_id=claim_id)
    assert evidence["claim_id"] == claim_id
    assert evidence["evidence"]


# ---------------------------------------------------------------- baseline
@pytest.mark.asyncio
async def test_run_single_agent_returns_an_answer(server_and_store):
    server, _ = server_and_store
    payload = await call(
        server, "run_single_agent", prompt="What is a bloom filter?", profile="mock"
    )
    assert payload["status"] == "completed"
    assert payload["answer"]


@pytest.mark.asyncio
async def test_comparison_requires_a_baseline(server_and_store):
    server, _ = server_and_store
    started = await call(
        server, "run_task", prompt="Do a thing", profile="mock", use_tools=False
    )
    task_id = started["task_id"]
    await wait_done(server, task_id)
    with pytest.raises(Exception):
        await call(server, "compare_with_baseline", task_id=task_id)


@pytest.mark.asyncio
async def test_comparison_when_baseline_requested(server_and_store):
    server, _ = server_and_store
    started = await call(
        server, "run_task", prompt="Do a thing", profile="mock",
        include_baseline=True, use_tools=False,
    )
    task_id = started["task_id"]
    await wait_done(server, task_id)
    await asyncio.sleep(0.1)
    comparison = await call(server, "compare_with_baseline", task_id=task_id)
    assert comparison["team"]["status"] == "completed"
    assert comparison["baseline"]["status"] == "completed"


# ---------------------------------------------------------------- validation
@pytest.mark.asyncio
async def test_empty_prompt_is_rejected(server_and_store):
    server, _ = server_and_store
    with pytest.raises(Exception):
        await call(server, "run_task", prompt="   ")


@pytest.mark.asyncio
async def test_worker_limit_is_validated(server_and_store):
    server, _ = server_and_store
    with pytest.raises(Exception):
        await call(server, "run_task", prompt="x", max_workers=99)


@pytest.mark.asyncio
async def test_unknown_profile_is_rejected(server_and_store):
    server, _ = server_and_store
    with pytest.raises(Exception):
        await call(server, "run_task", prompt="x", profile="does-not-exist")


@pytest.mark.asyncio
async def test_unknown_task_returns_unknown_status(server_and_store):
    server, _ = server_and_store
    status = await call(server, "get_task_status", task_id="run_missing")
    assert status["status"] == "unknown"


@pytest.mark.asyncio
async def test_unknown_task_result_raises_clear_error(server_and_store):
    """An unknown id must produce an error, not an empty success."""
    server, _ = server_and_store
    with pytest.raises(Exception):
        await call(server, "get_task_result", task_id="run_missing")


# ---------------------------------------------------------------- control
@pytest.mark.asyncio
async def test_reset_demo_data_clears_tasks(server_and_store):
    server, store = server_and_store
    started = await call(
        server, "run_task", prompt="Do a thing", profile="mock", use_tools=False
    )
    task_id = started["task_id"]
    await wait_done(server, task_id)
    assert store.get(task_id) is not None

    payload = await call(server, "reset_demo_data")
    assert payload["ok"] is True
    assert payload["removed"] >= 1
    assert store.get(task_id) is None


@pytest.mark.asyncio
async def test_list_tasks_returns_recent(server_and_store):
    server, _ = server_and_store
    started = await call(
        server, "run_task", prompt="Do a thing", profile="mock", use_tools=False
    )
    await wait_done(server, started["task_id"])
    payload = await call(server, "list_tasks")
    assert any(t["run_id"] == started["task_id"] for t in payload["tasks"])


@pytest.mark.asyncio
async def test_cancel_unknown_task_is_harmless(server_and_store):
    server, _ = server_and_store
    payload = await call(server, "cancel_task", task_id="run_missing")
    assert payload["cancelled"] is False


async def test_inline_runs_complete_before_returning(monkeypatch):
    """A serverless host freezes the process after the response, so the run must
    finish inside the request rather than in a background task."""
    monkeypatch.setenv("COC_INLINE_RUNS", "1")
    store = RunStore(":memory:")
    server = build_server(store)

    started = await call(server, "run_task", prompt="Explain how a write-ahead log works.")
    assert started["status"] == "completed"

    result = await call(server, "get_task_result", task_id=started["task_id"])
    assert result["status"] == "completed"
    assert result["answer"].strip()


async def test_ask_returns_a_usable_answer_in_one_call(monkeypatch):
    """A client that calls one tool and stops must still get an answer.

    ChatGPT called run_task once, saw only a task id, and answered from its own
    knowledge instead. The tool now returns the finished answer, its claims and
    the evidence behind each claim, so one call is enough.
    """
    monkeypatch.setenv("COC_INLINE_RUNS", "1")
    store = RunStore(":memory:")
    server = build_server(store)

    payload = await call(server, "ask", prompt="What is a Bloom filter?")

    assert payload["status"] == "completed"
    assert payload["answer"].strip()
    assert payload["claims"], "a usable answer must carry its claims"
    assert payload["claims"][0]["evidence"], "each claim must carry its evidence"
    assert payload["agents"], "the team must be reported"


async def test_run_task_also_returns_the_answer(monkeypatch):
    """run_task is the name the brief uses, so it must be just as usable."""
    monkeypatch.setenv("COC_INLINE_RUNS", "1")
    store = RunStore(":memory:")
    server = build_server(store)

    payload = await call(server, "run_task", prompt="What is a Bloom filter?")

    assert payload["status"] == "completed"
    assert payload["answer"].strip()
    assert payload["claims"]
