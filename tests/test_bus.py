"""Tests for the peer message bus.

The brief requires that any agent can message any other, so these tests assert
that property directly rather than assuming a manager-worker topology.
"""

from __future__ import annotations

import pytest

from coc.bus import BusError, MessageBus
from coc.models import AgentMessage, MessageType


def make_bus(*agents: str, max_messages: int = 50) -> MessageBus:
    bus = MessageBus("run_1", max_messages=max_messages)
    for agent in agents:
        bus.register(agent)
    return bus


@pytest.mark.asyncio
async def test_any_agent_can_message_any_other():
    bus = make_bus("a", "b", "c")
    await bus.send(
        AgentMessage(
            run_id="run_1",
            sender_agent_id="a",
            recipient_agent_id="c",
            message_type=MessageType.QUESTION,
            payload={"q": "status?"},
        )
    )
    received = await bus.receive("c")
    assert received is not None
    assert received.sender_agent_id == "a"
    assert received.payload["q"] == "status?"


@pytest.mark.asyncio
async def test_non_lead_agents_can_talk_directly():
    bus = make_bus("lead", "worker_1", "worker_2")
    await bus.send(
        AgentMessage(
            run_id="run_1",
            sender_agent_id="worker_1",
            recipient_agent_id="worker_2",
            message_type=MessageType.EVIDENCE,
            payload={"evidence_id": "ev_1"},
        )
    )
    assert ("worker_1", "worker_2") in bus.direct_pairs()
    assert await bus.receive("worker_2") is not None


@pytest.mark.asyncio
async def test_broadcast_reaches_everyone_but_sender():
    bus = make_bus("a", "b", "c")
    await bus.broadcast("a", MessageType.STATUS, {"stage": "review"})
    assert await bus.receive("b") is not None
    assert await bus.receive("c") is not None
    assert await bus.receive("a") is None


@pytest.mark.asyncio
async def test_unregistered_sender_is_rejected():
    bus = make_bus("a", "b")
    with pytest.raises(BusError, match="unregistered sender"):
        await bus.send(
            AgentMessage(
                run_id="run_1",
                sender_agent_id="impostor",
                recipient_agent_id="b",
                message_type=MessageType.STATUS,
            )
        )


@pytest.mark.asyncio
async def test_unknown_recipient_is_rejected():
    bus = make_bus("a")
    with pytest.raises(BusError, match="unknown recipient"):
        await bus.send(
            AgentMessage(
                run_id="run_1",
                sender_agent_id="a",
                recipient_agent_id="ghost",
                message_type=MessageType.STATUS,
            )
        )


@pytest.mark.asyncio
async def test_cross_run_message_is_rejected():
    bus = make_bus("a", "b")
    with pytest.raises(BusError, match="different run"):
        await bus.send(
            AgentMessage(
                run_id="run_other",
                sender_agent_id="a",
                recipient_agent_id="b",
                message_type=MessageType.STATUS,
            )
        )


@pytest.mark.asyncio
async def test_message_budget_is_enforced():
    bus = make_bus("a", "b", max_messages=2)
    for _ in range(2):
        await bus.send(
            AgentMessage(
                run_id="run_1",
                sender_agent_id="a",
                recipient_agent_id="b",
                message_type=MessageType.STATUS,
            )
        )
    with pytest.raises(BusError, match="budget"):
        await bus.send(
            AgentMessage(
                run_id="run_1",
                sender_agent_id="a",
                recipient_agent_id="b",
                message_type=MessageType.STATUS,
            )
        )


@pytest.mark.asyncio
async def test_lineage_walks_parent_links():
    bus = make_bus("a", "b")
    root = await bus.send(
        AgentMessage(
            run_id="run_1",
            sender_agent_id="a",
            recipient_agent_id="b",
            message_type=MessageType.TASK,
        )
    )
    reply = await bus.send(
        AgentMessage(
            run_id="run_1",
            sender_agent_id="b",
            recipient_agent_id="a",
            message_type=MessageType.RESULT,
            parent_message_id=root.message_id,
        )
    )
    chain = bus.lineage(reply.message_id)
    assert [m.message_id for m in chain] == [root.message_id, reply.message_id]


@pytest.mark.asyncio
async def test_receive_times_out_without_blocking():
    bus = make_bus("a")
    assert await bus.receive("a", timeout=0.01) is None
