"""End-to-end tests for the team runtime.

These assert the properties the brief actually asks for: dynamic team
formation, concurrent workers, a review loop that repairs specific claims, and
a final answer that does not assert unsupported material.
"""

from __future__ import annotations

import asyncio

import pytest

from coc.models import ClaimStatus, RunStatus
from coc.providers import Completion, MockProvider
from coc.runtime import RunLimits, TeamRuntime, parse_work_output


@pytest.mark.asyncio
async def test_run_completes_and_creates_team_for_the_prompt():
    runtime = TeamRuntime(MockProvider())
    result = await runtime.run("Explain the tradeoffs of two caching strategies", "run_a")

    assert result.status is RunStatus.COMPLETED
    assert result.metrics.agents_created >= 2
    assert result.metrics.messages_sent >= 1
    assert result.answer


@pytest.mark.asyncio
async def test_unsupported_figure_is_caught_and_repaired():
    runtime = TeamRuntime(MockProvider(), limits=RunLimits(max_review_rounds=2))
    result = await runtime.run("Quantify the improvement of a cache", "run_b")

    assert result.reviews, "the reviewer should have raised at least one issue"
    repaired = [c for c in result.claims if c.revision > 0]
    assert repaired, "at least one claim should have been revised"
    assert all(c.status is ClaimStatus.ACCEPTED for c in repaired)


@pytest.mark.asyncio
async def test_no_claim_is_accepted_without_evidence():
    runtime = TeamRuntime(MockProvider())
    result = await runtime.run("Summarise a technical decision", "run_c")

    index = result.evidence_index()
    for claim in result.claims:
        if claim.status is ClaimStatus.ACCEPTED:
            assert claim.is_supported(index), f"accepted without support: {claim.text}"


@pytest.mark.asyncio
async def test_unresolved_claims_are_labelled_not_asserted():
    runtime = TeamRuntime(MockProvider(), limits=RunLimits(max_review_rounds=0))
    result = await runtime.run("Quantify something", "run_d")

    unresolved = result.unresolved_claims()
    if unresolved:
        assert "Unresolved" in result.answer


@pytest.mark.asyncio
async def test_workers_run_concurrently():
    """Three independent subtasks must overlap, not run one after another."""

    class SlowProvider(MockProvider):
        def __init__(self) -> None:
            super().__init__()
            self.in_flight = 0
            self.peak = 0

        async def complete(self, system: str, user: str, *, temperature: float = 0.2):
            if "PLANNER" in system or "REVIEWER" in system or "SYNTHESIS" in system:
                return await super().complete(system, user, temperature=temperature)
            self.in_flight += 1
            self.peak = max(self.peak, self.in_flight)
            await asyncio.sleep(0.05)
            self.in_flight -= 1
            return await super().complete(system, user, temperature=temperature)

    provider = SlowProvider()
    runtime = TeamRuntime(provider, limits=RunLimits(max_workers=4))
    await runtime.run("Do three independent things", "run_e")
    assert provider.peak >= 2, "independent subtasks did not overlap"


@pytest.mark.asyncio
async def test_failing_worker_does_not_lose_the_run():
    class FlakyProvider(MockProvider):
        def __init__(self) -> None:
            super().__init__()
            self.calls = 0

        async def complete(self, system: str, user: str, *, temperature: float = 0.2):
            if "PLANNER" not in system and "REVIEWER" not in system and "SYNTHESIS" not in system:
                self.calls += 1
                if self.calls == 1:
                    raise RuntimeError("simulated worker failure")
            return await super().complete(system, user, temperature=temperature)

    runtime = TeamRuntime(FlakyProvider())
    result = await runtime.run("Do several things", "run_f")
    assert result.status is RunStatus.COMPLETED
    assert result.answer


@pytest.mark.asyncio
async def test_wall_clock_budget_is_enforced():
    class HangingProvider(MockProvider):
        async def complete(self, system: str, user: str, *, temperature: float = 0.2):
            if "PLANNER" in system:
                await asyncio.sleep(5)
            return await super().complete(system, user, temperature=temperature)

    runtime = TeamRuntime(HangingProvider(), limits=RunLimits(wall_clock_seconds=0.2))
    result = await runtime.run("Anything", "run_g")
    assert result.status is RunStatus.FAILED
    assert "wall-clock" in result.error


def test_parse_work_output_extracts_claims_and_evidence():
    text = (
        'CLAIM: Throughput was 100 requests. EVIDENCE: source=https://a.example excerpt="100 requests"\n'
        'CLAIM: Cost fell 12 percent. EVIDENCE: calc="12 = 3/25*100" inputs={"a": 3, "b": 25}'
    )
    parsed = parse_work_output(text, "agent_1")
    assert len(parsed.claims) == 2
    assert len(parsed.evidence) == 2
    assert parsed.claims[0].claim_type.value == "sourced_fact"
    assert parsed.claims[1].claim_type.value == "calculation"


def test_parse_work_output_ignores_prose_without_markers():
    parsed = parse_work_output("I think the answer is probably fine.", "agent_1")
    assert parsed.claims == []
    assert parsed.evidence == []


@pytest.mark.asyncio
async def test_metrics_are_recorded():
    runtime = TeamRuntime(MockProvider())
    result = await runtime.run("Do a thing", "run_h")
    m = result.metrics
    assert m.model_calls > 0
    assert m.total_tokens > 0
    assert m.wall_clock_seconds > 0
    assert m.claims_total == len(result.claims)
