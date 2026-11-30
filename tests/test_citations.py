"""Tests for citation integrity and replay honesty.

These cover the failure the project exists to prevent: an answer that looks
better sourced than it is.
"""

from __future__ import annotations

import pytest

from coc.models import ClaimStatus, RunStatus
from coc.providers import Completion, MockProvider
from coc.replay import ReplayProvider, save_fixture
from coc.runtime import RunLimits, TeamRuntime, _strip_invalid_citations


@pytest.mark.parametrize(
    "answer,accepted,expected",
    [
        ("Fact one [1]. Fact two [2].", 2, "Fact one [1]. Fact two [2]."),
        ("Fact one [1]. Fact two [5].", 1, "Fact one [1]. Fact two."),
        ("Only [3] here.", 0, "Only here."),
        ("No citations at all.", 0, "No citations at all."),
        ("A [1] and B [2] and C [9].", 2, "A [1] and B [2] and C."),
    ],
)
def test_invalid_citations_are_removed(answer, accepted, expected):
    assert _strip_invalid_citations(answer, accepted) == expected


def test_citation_removal_does_not_leave_double_spaces():
    cleaned = _strip_invalid_citations("Alpha [7] beta.", 0)
    assert "  " not in cleaned
    assert cleaned == "Alpha beta."


@pytest.mark.asyncio
async def test_replay_returns_nothing_for_unrecorded_prompts(tmp_path):
    fixture = tmp_path / "r.json"
    save_fixture([], model="m", path=fixture)
    provider = ReplayProvider(fixture)
    result = await provider.complete("unknown system", "unknown user")
    assert result.text == "", "an unrecorded prompt must not produce an assertable claim"


@pytest.mark.asyncio
async def test_unrecorded_replay_produces_no_accepted_claims(tmp_path):
    """With nothing recorded, the run must fail loudly rather than assert."""
    fixture = tmp_path / "r.json"
    save_fixture([], model="m", path=fixture)
    runtime = TeamRuntime(
        ReplayProvider(fixture),
        limits=RunLimits(max_workers=1, max_review_rounds=1),
    )
    result = await runtime.run("A prompt with no recording", "run_unrecorded")
    assert result.metrics.claims_accepted == 0
    assert result.status is RunStatus.FAILED
    assert "no JSON object" in result.error


@pytest.mark.asyncio
async def test_synthesis_cannot_cite_more_claims_than_exist():
    """A synthesis model that invents citations must not keep them."""

    class OvercitingProvider(MockProvider):
        async def complete(self, system, user, *, temperature=0.2):
            if "SYNTHESIS" in system:
                return Completion(
                    text="Claim one [1]. Claim two [2]. Claim three [3]. Claim four [4].",
                    prompt_tokens=10,
                    completion_tokens=10,
                )
            return await super().complete(system, user, temperature=temperature)

    runtime = TeamRuntime(
        OvercitingProvider(), limits=RunLimits(max_workers=1, max_review_rounds=1)
    )
    result = await runtime.run("Quantify something", "run_overcite")

    accepted = result.metrics.claims_accepted
    import re

    cited = {int(n) for n in re.findall(r"\[(\d+)\]", result.answer)}
    assert all(1 <= n <= accepted for n in cited), (
        f"answer cites {sorted(cited)} but only {accepted} claims were accepted"
    )
