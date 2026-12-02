"""Typed domain models for the Chain of Command runtime.

Every message, task, claim and evidence record that crosses a boundary is
validated here once, at the edge. Inside the runtime the types are trusted.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class MessageType(str, Enum):
    TASK = "task"
    RESULT = "result"
    EVIDENCE = "evidence"
    REVIEW = "review"
    REVISION_REQUEST = "revision_request"
    STATUS = "status"
    QUESTION = "question"
    ANSWER = "answer"


class ClaimType(str, Enum):
    SOURCED_FACT = "sourced_fact"
    CALCULATION = "calculation"
    INFERENCE = "inference"
    ASSUMPTION = "assumption"
    RECOMMENDATION = "recommendation"


class ClaimStatus(str, Enum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    UNRESOLVED = "unresolved"


class IssueType(str, Enum):
    MISSING_EVIDENCE = "missing_evidence"
    UNTRACEABLE_NUMBER = "untraceable_number"
    CONTRADICTION = "contradiction"
    INVALID_CITATION = "invalid_citation"
    INCONSISTENT_WITH_DECISION = "inconsistent_with_decision"
    UNSUPPORTED_ASSUMPTION = "unsupported_assumption"


class RunStatus(str, Enum):
    PENDING = "pending"
    PLANNING = "planning"
    EXECUTING = "executing"
    REVIEWING = "reviewing"
    SYNTHESIZING = "synthesizing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class EvidenceKind(str, Enum):
    RETRIEVED_PASSAGE = "retrieved_passage"
    TOOL_RESULT = "tool_result"
    CALCULATION = "calculation"
    DATASET_ROW = "dataset_row"


class Evidence(BaseModel):
    """A single piece of support for a claim.

    A bare URL is not evidence. Either a retrieved excerpt is stored, or a
    reproducible calculation with its inputs is stored.
    """

    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(default_factory=lambda: new_id("ev"))
    kind: EvidenceKind
    source_ref: str = Field(description="URL, document locator, or tool name")
    excerpt: str = Field(default="", description="Retrieved text or structured output")
    locator: str = Field(default="", description="Page, line, row, or JSON path")
    calculation: str = Field(default="", description="Formula or code used")
    inputs: dict[str, Any] = Field(default_factory=dict)
    retrieved_at: datetime = Field(default_factory=utcnow)
    produced_by: str = Field(default="", description="Agent id that gathered it")

    @field_validator("excerpt")
    @classmethod
    def _excerpt_not_blank_for_passages(cls, v: str, info) -> str:
        kind = info.data.get("kind")
        if kind == EvidenceKind.RETRIEVED_PASSAGE and not v.strip():
            raise ValueError("a retrieved passage must carry its excerpt")
        return v


class Claim(BaseModel):
    """A material statement in the final answer, with its support."""

    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(default_factory=lambda: new_id("cl"))
    text: str
    claim_type: ClaimType
    evidence_ids: list[str] = Field(default_factory=list)
    status: ClaimStatus = ClaimStatus.PROPOSED
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    originating_agent: str = ""
    revision: int = 0
    notes: str = ""

    def is_supported(self, evidence_by_id: dict[str, Evidence]) -> bool:
        """A claim is supported only if every referenced evidence exists.

        Assumptions and recommendations are allowed to stand without evidence,
        but they must be labelled as such in the final answer.
        """
        if self.claim_type in (ClaimType.ASSUMPTION, ClaimType.RECOMMENDATION):
            return True
        if not self.evidence_ids:
            return False
        return all(eid in evidence_by_id for eid in self.evidence_ids)


class ReviewIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str
    issue_type: IssueType
    explanation: str
    evidence_required: str = ""
    responsible_agent: str = ""
    suggested_repair: str = ""


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_id: str = Field(default_factory=lambda: new_id("rv"))
    reviewer_agent: str
    target_agent: str
    issues: list[ReviewIssue] = Field(default_factory=list)
    round: int = 1
    created_at: datetime = Field(default_factory=utcnow)

    @property
    def passed(self) -> bool:
        return not self.issues


class AgentMessage(BaseModel):
    """Envelope for any agent-to-agent message.

    `recipient_agent_id` may be a concrete id or the literal "*" for a
    broadcast. Any registered agent may address any other; the bus enforces
    identity and run scoping, not a fixed conversation graph.
    """

    model_config = ConfigDict(extra="forbid")

    message_id: str = Field(default_factory=lambda: new_id("msg"))
    run_id: str
    sender_agent_id: str
    recipient_agent_id: str
    message_type: MessageType
    payload: dict[str, Any] = Field(default_factory=dict)
    evidence_refs: list[str] = Field(default_factory=list)
    parent_message_id: str | None = None
    correlation_id: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    status: Literal["queued", "delivered", "failed"] = "queued"

    @field_validator("recipient_agent_id")
    @classmethod
    def _recipient_present(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("recipient_agent_id is required (use '*' to broadcast)")
        return v


class SubTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(default_factory=lambda: new_id("tk"))
    title: str
    instruction: str
    capability: str = Field(description="Generic capability, not a topic")
    depends_on: list[str] = Field(default_factory=list)
    assigned_agent_id: str | None = None
    status: Literal["pending", "running", "done", "failed"] = "pending"
    result: str = ""
    error: str = ""


class AgentSpec(BaseModel):
    """A specialist created for one prompt. Roles are generated, not fixed."""

    model_config = ConfigDict(extra="forbid")

    agent_id: str = Field(default_factory=lambda: new_id("ag"))
    role: str
    capability: str
    system_prompt: str
    task_id: str | None = None


class TaskGraph(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goal: str
    constraints: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    subtasks: list[SubTask] = Field(default_factory=list)

    def ready_tasks(self, completed: set[str]) -> list[SubTask]:
        """Subtasks whose dependencies are all satisfied and not yet started."""
        return [
            t
            for t in self.subtasks
            if t.status == "pending" and all(d in completed for d in t.depends_on)
        ]


class RunMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    wall_clock_seconds: float = 0.0
    agents_created: int = 0
    messages_sent: int = 0
    review_rounds: int = 0
    claims_total: int = 0
    claims_accepted: int = 0
    claims_unresolved: int = 0
    tool_calls: int = 0
    evidence_from_tools: int = 0
    injection_attempts: int = 0
    provider_errors: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @property
    def evidence_coverage(self) -> float:
        if self.claims_total == 0:
            return 0.0
        return self.claims_accepted / self.claims_total


class RunResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    prompt: str
    status: RunStatus = RunStatus.PENDING
    answer: str = ""
    claims: list[Claim] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    reviews: list[Review] = Field(default_factory=list)
    # The team that was actually created. Kept separately from `claims` so a
    # trace still shows who did the work when no claim survives review.
    agents: list[AgentSpec] = Field(default_factory=list)
    metrics: RunMetrics = Field(default_factory=RunMetrics)
    model_profile: str = ""
    error: str = ""
    created_at: datetime = Field(default_factory=utcnow)

    def evidence_index(self) -> dict[str, Evidence]:
        return {e.evidence_id: e for e in self.evidence}

    def unresolved_claims(self) -> list[Claim]:
        return [c for c in self.claims if c.status == ClaimStatus.UNRESOLVED]
