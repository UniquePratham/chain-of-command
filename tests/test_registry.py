"""Tests for the evidence and claim registries.

These cover the behaviour that makes the project different from a chat demo:
a claim is only accepted when its evidence exists and supports it.
"""

from __future__ import annotations

import pytest

from coc.models import Claim, ClaimStatus, ClaimType, Evidence, EvidenceKind
from coc.registry import ClaimRegistry, EvidenceRegistry, find_contradictions


@pytest.fixture
def registries():
    ev = EvidenceRegistry()
    return ev, ClaimRegistry(ev)


def test_claim_without_evidence_is_rejected(registries):
    _, claims = registries
    claim = claims.add(Claim(text="The service handles 5000 requests.", claim_type=ClaimType.SOURCED_FACT))
    issues = claims.validate(claim)
    assert len(issues) == 1
    assert issues[0].issue_type.value == "missing_evidence"


def test_claim_with_stored_passage_is_accepted(registries):
    ev, claims = registries
    evidence = ev.add(
        Evidence(
            kind=EvidenceKind.RETRIEVED_PASSAGE,
            source_ref="https://example.org/report",
            excerpt="The service handled 5000 requests per second in the trial.",
        )
    )
    claim = claims.add(
        Claim(
            text="The service handles 5000 requests.",
            claim_type=ClaimType.SOURCED_FACT,
            evidence_ids=[evidence.evidence_id],
        )
    )
    assert claims.validate(claim) == []


def test_dangling_evidence_id_is_invalid_citation(registries):
    _, claims = registries
    claim = claims.add(
        Claim(
            text="Latency fell.",
            claim_type=ClaimType.SOURCED_FACT,
            evidence_ids=["ev_does_not_exist"],
        )
    )
    issues = claims.validate(claim)
    assert any(i.issue_type.value == "invalid_citation" for i in issues)


def test_passage_without_excerpt_is_not_evidence(registries):
    """A passage with no stored excerpt cannot be constructed at all.

    The model refuses it at the boundary, which is stronger than rejecting it
    later: there is no way to create a URL-only 'evidence' record.
    """
    with pytest.raises(Exception, match="must carry its excerpt"):
        Evidence(kind=EvidenceKind.RETRIEVED_PASSAGE, source_ref="https://example.org", excerpt="")


def test_untraceable_number_is_flagged(registries):
    ev, claims = registries
    evidence = ev.add(
        Evidence(
            kind=EvidenceKind.RETRIEVED_PASSAGE,
            source_ref="https://example.org",
            excerpt="The trial ran for three weeks.",
        )
    )
    claim = claims.add(
        Claim(
            text="Throughput reached 47 percent.",
            claim_type=ClaimType.SOURCED_FACT,
            evidence_ids=[evidence.evidence_id],
        )
    )
    issues = claims.validate(claim)
    assert any(i.issue_type.value == "untraceable_number" for i in issues)


def test_calculation_without_formula_is_flagged(registries):
    ev, claims = registries
    evidence = ev.add(
        Evidence(kind=EvidenceKind.CALCULATION, source_ref="worker", calculation="", inputs={})
    )
    claim = claims.add(
        Claim(
            text="The ratio is 12.",
            claim_type=ClaimType.CALCULATION,
            evidence_ids=[evidence.evidence_id],
        )
    )
    issues = claims.validate(claim)
    assert any(i.issue_type.value == "untraceable_number" for i in issues)


def test_assumption_needs_no_evidence_but_is_typed(registries):
    _, claims = registries
    claim = claims.add(
        Claim(text="Assume traffic doubles.", claim_type=ClaimType.ASSUMPTION)
    )
    assert claims.validate(claim) == []


def test_contradiction_between_two_accepted_claims(registries):
    ev, claims = registries
    e1 = ev.add(
        Evidence(kind=EvidenceKind.RETRIEVED_PASSAGE, source_ref="a", excerpt="throughput was 100")
    )
    e2 = ev.add(
        Evidence(kind=EvidenceKind.RETRIEVED_PASSAGE, source_ref="b", excerpt="throughput was 200")
    )
    c1 = claims.add(
        Claim(
            text="Measured throughput was 100.",
            claim_type=ClaimType.SOURCED_FACT,
            evidence_ids=[e1.evidence_id],
            status=ClaimStatus.ACCEPTED,
        )
    )
    claims.add(
        Claim(
            text="Measured throughput was 200.",
            claim_type=ClaimType.SOURCED_FACT,
            evidence_ids=[e2.evidence_id],
            status=ClaimStatus.ACCEPTED,
        )
    )
    issues = find_contradictions(claims.all())
    assert issues
    assert issues[0].issue_type.value == "contradiction"
    assert issues[0].claim_id == c1.claim_id


def test_contradiction_between_two_proposed_claims_is_caught(registries):
    """Two workers in the same round can disagree before either is accepted.

    Regression: the check originally only looked at accepted claims, so a
    same-round disagreement was never detected.
    """
    ev, claims = registries
    e1 = ev.add(
        Evidence(kind=EvidenceKind.RETRIEVED_PASSAGE, source_ref="a", excerpt="throughput was 100")
    )
    e2 = ev.add(
        Evidence(kind=EvidenceKind.RETRIEVED_PASSAGE, source_ref="b", excerpt="throughput was 200")
    )
    claims.add(
        Claim(
            text="Measured throughput was 100.",
            claim_type=ClaimType.SOURCED_FACT,
            evidence_ids=[e1.evidence_id],
        )
    )
    claims.add(
        Claim(
            text="Measured throughput was 200.",
            claim_type=ClaimType.SOURCED_FACT,
            evidence_ids=[e2.evidence_id],
        )
    )
    issues = find_contradictions(claims.all())
    assert len(issues) == 2, "both sides of the disagreement must be flagged"
    assert {i.issue_type.value for i in issues} == {"contradiction"}


def test_rejected_claims_are_excluded_from_contradiction_check(registries):
    ev, claims = registries
    e1 = ev.add(
        Evidence(kind=EvidenceKind.RETRIEVED_PASSAGE, source_ref="a", excerpt="throughput was 100")
    )
    e2 = ev.add(
        Evidence(kind=EvidenceKind.RETRIEVED_PASSAGE, source_ref="b", excerpt="throughput was 200")
    )
    claims.add(
        Claim(
            text="Measured throughput was 100.",
            claim_type=ClaimType.SOURCED_FACT,
            evidence_ids=[e1.evidence_id],
            status=ClaimStatus.ACCEPTED,
        )
    )
    claims.add(
        Claim(
            text="Measured throughput was 200.",
            claim_type=ClaimType.SOURCED_FACT,
            evidence_ids=[e2.evidence_id],
            status=ClaimStatus.REJECTED,
        )
    )
    assert find_contradictions(claims.all()) == []


def test_no_contradiction_when_values_agree(registries):
    ev, claims = registries
    e1 = ev.add(
        Evidence(kind=EvidenceKind.RETRIEVED_PASSAGE, source_ref="a", excerpt="throughput was 100")
    )
    e2 = ev.add(
        Evidence(kind=EvidenceKind.RETRIEVED_PASSAGE, source_ref="b", excerpt="throughput was 100")
    )
    for src in (e1, e2):
        claims.add(
            Claim(
                text="Measured throughput was 100.",
                claim_type=ClaimType.SOURCED_FACT,
                evidence_ids=[src.evidence_id],
                status=ClaimStatus.ACCEPTED,
            )
        )
    assert find_contradictions(claims.all()) == []
