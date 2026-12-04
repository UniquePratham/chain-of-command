"""Tests for the keyless provider.

The keyless profile is what a judge calls, because the submission rules forbid
requiring a key. It answers from real tool results, so the two things that can
go wrong are: it retrieves nothing, or it accepts a source that is not about the
question.
"""

from __future__ import annotations

import pytest

from coc.keyless import (
    KeylessProvider,
    _is_relevant,
    _is_searchable,
    _query_variants,
    extract_subject,
    needs_live_data,
    split_questions,
)
from coc.tools import ToolBox, ToolResult


def test_subject_strips_the_instruction_wrapper():
    assert extract_subject("What is a Bloom filter?") == "Bloom filter"
    assert extract_subject("Explain how a write-ahead log works.").startswith(
        "write-ahead log"
    )


def test_variants_are_ordered_most_specific_first():
    variants = _query_variants("Bloom filters and cuckoo filters for a cache layer")
    assert variants[0] == "Bloom filters and cuckoo filters for a cache layer"
    assert variants[-1] == "bloom"
    assert len(variants) == len(set(variants))


def test_relevance_rejects_an_unrelated_excerpt():
    assert not _is_relevant("Bloom filter", "The history of the Ottoman Empire.")


def test_relevance_accepts_a_matching_excerpt():
    assert _is_relevant(
        "Bloom filter",
        "A Bloom filter is a space-efficient probabilistic data structure.",
    )


def test_compound_subject_still_accepts_a_correct_source():
    """A compound question must not reject the article that answers its head term.

    The gate is applied to the query that retrieved the result. Applying it to
    the full subject rejected a correct Bloom filter article, because the
    subject shares too few words with it, and the run returned no claims at all.
    """
    subject = (
        "Bloom filters and cuckoo filters for a cache layer, "
        "and recommend one for a write-heavy workload"
    )
    excerpt = (
        "In computing, a Bloom filter is a space-efficient probabilistic data "
        "structure used to test whether an element is a member of a set."
    )
    assert not _is_relevant(subject, excerpt)
    assert _is_relevant("Bloom filters", excerpt)


class _StubToolBox(ToolBox):
    """Returns a fixed result for the first query that matches a head term."""

    def __init__(self, excerpt: str, match: str) -> None:
        super().__init__(max_calls=8)
        self._excerpt = excerpt
        self._match = match
        self.queries: list[str] = []

    async def call(self, name: str, **kwargs):  # noqa: ANN003, ANN201
        query = kwargs.get("query", "")
        self.queries.append(f"{name}:{query}")
        if self._match.lower() in query.lower():
            return ToolResult(
                tool=name,
                ok=True,
                source_ref="https://example.test/article",
                excerpt=self._excerpt,
            )
        return ToolResult(tool=name, ok=False, error="no result")


@pytest.mark.asyncio
async def test_research_returns_a_claim_for_a_compound_question():
    excerpt = (
        "In computing, a Bloom filter is a space-efficient probabilistic data "
        "structure used to test whether an element is a member of a set."
    )
    toolbox = _StubToolBox(excerpt, match="Bloom filters")
    provider = KeylessProvider(toolbox=toolbox)
    provider._goal = (
        "Bloom filters and cuckoo filters for a cache layer, "
        "and recommend one for a write-heavy workload"
    )

    # The instruction carries the subject the planner wrote for this subtask.
    text = await provider._research("Find an authoritative overview of: Bloom filters")

    assert "CLAIM:" in text
    assert "EVIDENCE:" in text
    assert "https://example.test/article" in text


@pytest.mark.asyncio
async def test_research_returns_nothing_when_no_source_matches():
    """A fallback must return nothing assertable, not a placeholder claim."""
    toolbox = _StubToolBox("The history of the Ottoman Empire.", match="zzz")
    provider = KeylessProvider(toolbox=toolbox)
    provider._goal = "Bloom filter"

    assert await provider._research("Explain it.") == ""


def test_live_data_questions_are_detected():
    """A question about the present moment cannot be answered from an
    encyclopedia, and guessing is worse than refusing."""
    assert needs_live_data("What is the current time in Washington DC?")
    assert needs_live_data("What is the weather in Kolkata right now?")
    assert needs_live_data("Who is the current CEO of X?")
    assert needs_live_data("What is the current stock price of Apple?")
    assert not needs_live_data("What is a Bloom filter?")
    assert not needs_live_data("When was IIT Kharagpur founded?")


def test_multi_question_prompts_are_split():
    parts = split_questions(
        "When was IIT Kharagpur founded and who was its first director?"
    )
    assert len(parts) == 2
    assert "founded" in parts[0]
    assert "director" in parts[1]


def test_and_inside_a_noun_phrase_is_not_split():
    """'research and development' is one subject, not two questions."""
    assert split_questions("What is research and development?") == [
        "What is research and development?"
    ]


def test_a_fragment_is_not_searchable():
    """'?' and 'def f(x): return x + 1' have no subject. Searching for them
    returns an unrelated article that the answer then asserts as fact."""
    assert not _is_searchable("?")
    assert not _is_searchable("def f(x): return x + 1")
    assert _is_searchable("Bloom filter")


def test_a_single_common_word_must_be_the_subject_of_the_excerpt():
    """'current' appears in an article about electric current, so a 1-of-1
    overlap scores 1.0. The word must lead the excerpt, not merely appear."""
    # The word is in the body but the article is about something else.
    assert not _is_relevant(
        "current",
        "Ohm's law relates voltage and resistance. The current through a "
        "conductor is proportional to the applied voltage.",
    )
    # The word leads the excerpt, so the article is about it.
    assert _is_relevant(
        "current", "Current is the rate at which charge flows through a circuit."
    )


@pytest.mark.asyncio
async def test_live_data_question_returns_nothing():
    """The provider must refuse rather than answer with a wrong article."""
    toolbox = _StubToolBox("Electric current is a flow of charged particles.", "current")
    provider = KeylessProvider(toolbox=toolbox)
    provider._live = True
    assert await provider._research("Find an overview of: current time") == ""
