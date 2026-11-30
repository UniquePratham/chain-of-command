"""Asynchronous peer message bus.

Any registered agent in a run may address any other agent in the same run,
directly or by broadcast. The bus enforces three things and nothing more:

1. the sender is a registered agent in this run (no impersonation),
2. the recipient is registered in this run, or is the broadcast target,
3. the run is not over its message budget.

It deliberately does not impose a manager-worker topology.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict

from .models import AgentMessage, MessageType


class BusError(RuntimeError):
    pass


class MessageBus:
    def __init__(self, run_id: str, max_messages: int = 500) -> None:
        self.run_id = run_id
        self.max_messages = max_messages
        self._registered: set[str] = set()
        self._inboxes: dict[str, asyncio.Queue[AgentMessage]] = defaultdict(asyncio.Queue)
        self._history: list[AgentMessage] = []
        self._lock = asyncio.Lock()

    # ---- membership -------------------------------------------------
    def register(self, agent_id: str) -> None:
        self._registered.add(agent_id)
        self._inboxes[agent_id]  # materialise the queue

    def unregister(self, agent_id: str) -> None:
        self._registered.discard(agent_id)

    @property
    def registered(self) -> frozenset[str]:
        return frozenset(self._registered)

    @property
    def history(self) -> tuple[AgentMessage, ...]:
        return tuple(self._history)

    # ---- sending ----------------------------------------------------
    async def send(self, message: AgentMessage) -> AgentMessage:
        async with self._lock:
            if message.run_id != self.run_id:
                raise BusError("message belongs to a different run")
            if message.sender_agent_id not in self._registered:
                raise BusError(f"unregistered sender: {message.sender_agent_id}")
            if len(self._history) >= self.max_messages:
                raise BusError("message budget exhausted for this run")

            if message.recipient_agent_id == "*":
                targets = [a for a in self._registered if a != message.sender_agent_id]
            else:
                if message.recipient_agent_id not in self._registered:
                    raise BusError(f"unknown recipient: {message.recipient_agent_id}")
                targets = [message.recipient_agent_id]

            message.status = "delivered"
            self._history.append(message)
            for target in targets:
                await self._inboxes[target].put(message)
            return message

    async def broadcast(
        self,
        sender: str,
        message_type: MessageType,
        payload: dict,
        *,
        correlation_id: str | None = None,
    ) -> AgentMessage:
        return await self.send(
            AgentMessage(
                run_id=self.run_id,
                sender_agent_id=sender,
                recipient_agent_id="*",
                message_type=message_type,
                payload=payload,
                correlation_id=correlation_id,
            )
        )

    # ---- receiving --------------------------------------------------
    async def receive(self, agent_id: str, timeout: float = 0.05) -> AgentMessage | None:
        if agent_id not in self._registered:
            raise BusError(f"unregistered receiver: {agent_id}")
        try:
            return await asyncio.wait_for(self._inboxes[agent_id].get(), timeout=timeout)
        except asyncio.TimeoutError:
            return None

    def drain(self, agent_id: str) -> list[AgentMessage]:
        out: list[AgentMessage] = []
        q = self._inboxes.get(agent_id)
        if q is None:
            return out
        while not q.empty():
            out.append(q.get_nowait())
        return out

    # ---- audit ------------------------------------------------------
    def lineage(self, message_id: str) -> list[AgentMessage]:
        """Walk parent links back to the root of a conversation."""
        by_id = {m.message_id: m for m in self._history}
        chain: list[AgentMessage] = []
        current = by_id.get(message_id)
        seen: set[str] = set()
        while current is not None and current.message_id not in seen:
            seen.add(current.message_id)
            chain.append(current)
            current = by_id.get(current.parent_message_id) if current.parent_message_id else None
        return list(reversed(chain))

    def direct_pairs(self) -> set[tuple[str, str]]:
        """Distinct (sender, recipient) pairs, excluding broadcasts."""
        return {
            (m.sender_agent_id, m.recipient_agent_id)
            for m in self._history
            if m.recipient_agent_id != "*"
        }
