"""Evidence and claim registries.

The registry is the reason this project is not a chat demo. A claim is only
accepted when the evidence it points at exists and actually supports it. A URL
on its own is never treated as proof that the source was read.
"""

from __future__ import annotations

import re

from .models import Claim, ClaimStatus, ClaimType, Evidence, EvidenceKind, ReviewIssue, IssueType

_NUMBER_RE = re.compile(r"\b\d[\d,]*(?:\.\d+)?\b")


def _normalise_claim_text(text: str) -> str:
    """Lowercase, strip punctuation and collapse whitespace for dedupe."""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "of", "to", "in", "on", "for", "and", "or", "that", "this", "it", "its",
    "as", "by", "with", "from", "at", "which", "can", "will", "has", "have",
    "had", "not", "but", "also", "such", "used", "use", "using",
}


def _content_tokens(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in tokens if t not in _STOPWORDS and len(t) > 2}


def _near_duplicate(a: str, b: str, threshold: float = 0.72) -> bool:
    """Jaccard similarity on content words.

    Two workers often restate the same fact in slightly different words. Exact
    matching misses that, and the final answer then repeats itself.
    """
    ta, tb = _content_tokens(a), _content_tokens(b)
    if not ta or not tb:
        return False
    overlap = len(ta & tb) / len(ta | tb)
    return overlap >= threshold


class EvidenceRegistry:
    def __init__(self) -> None:
        self._items: dict[str, Evidence] = {}
        self._by_content: dict[tuple[str, str], str] = {}

    def add(self, evidence: Evidence) -> Evidence:
        """Store evidence, reusing an existing record for identical content.

        Three workers that fetch the same passage should not create three
        evidence records; the claim should point at one.
        """
        key = (evidence.source_ref, evidence.excerpt or evidence.calculation)
        existing = self._by_content.get(key)
        if existing is not None:
            return self._items[existing]
        self._items[evidence.evidence_id] = evidence
        self._by_content[key] = evidence.evidence_id
        return evidence

    def get(self, evidence_id: str) -> Evidence | None:
        return self._items.get(evidence_id)

    def all(self) -> list[Evidence]:
        return list(self._items.values())

    def __len__(self) -> int:
        return len(self._items)

    def __contains__(self, evidence_id: object) -> bool:
        return evidence_id in self._items


class ClaimRegistry:
    def __init__(self, evidence: EvidenceRegistry) -> None:
        self._evidence = evidence
        self._claims: dict[str, Claim] = {}
        self._by_text: dict[str, str] = {}

    def add(self, claim: Claim) -> Claim:
        """Store a claim, merging a duplicate into the existing record.

        Two workers that independently assert the same fact should produce one
        claim with both evidence references, not two near-identical lines in the
        final answer. Exact matches are caught by the text index; paraphrases are
        caught by a Jaccard check against recent claims.
        """
        key = _normalise_claim_text(claim.text)
        existing_id = self._by_text.get(key)
        if existing_id is not None:
            return self._merge(self._claims[existing_id], claim)

        for other in self._claims.values():
            if _near_duplicate(other.text, claim.text):
                return self._merge(other, claim)

        self._claims[claim.claim_id] = claim
        self._by_text[key] = claim.claim_id
        return claim

    @staticmethod
    def _merge(target: Claim, incoming: Claim) -> Claim:
        for eid in incoming.evidence_ids:
            if eid not in target.evidence_ids:
                target.evidence_ids.append(eid)
        return target

    def get(self, claim_id: str) -> Claim | None:
        return self._claims.get(claim_id)

    def all(self) -> list[Claim]:
        return list(self._claims.values())

    def by_status(self, status: ClaimStatus) -> list[Claim]:
        return [c for c in self._claims.values() if c.status == status]

    def __len__(self) -> int:
        return len(self._claims)

    # ---- validation -------------------------------------------------
    def validate(self, claim: Claim) -> list[ReviewIssue]:
        """Return every reason this claim cannot be accepted as written."""
        issues: list[ReviewIssue] = []
        index = {e.evidence_id: e for e in self._evidence.all()}

        if claim.claim_type in (ClaimType.ASSUMPTION, ClaimType.RECOMMENDATION):
            return issues

        if not claim.evidence_ids:
            issues.append(
                ReviewIssue(
                    claim_id=claim.claim_id,
                    issue_type=IssueType.MISSING_EVIDENCE,
                    explanation="claim asserts a fact but references no evidence",
                    evidence_required="a retrieved passage or a reproducible calculation",
                    responsible_agent=claim.originating_agent,
                )
            )
            return issues

        for eid in claim.evidence_ids:
            ev = index.get(eid)
            if ev is None:
                issues.append(
                    ReviewIssue(
                        claim_id=claim.claim_id,
                        issue_type=IssueType.INVALID_CITATION,
                        explanation=f"evidence {eid} does not exist in the registry",
                        evidence_required="a stored evidence record",
                        responsible_agent=claim.originating_agent,
                    )
                )
                continue
            if ev.kind is EvidenceKind.RETRIEVED_PASSAGE and not ev.excerpt.strip():
                issues.append(
                    ReviewIssue(
                        claim_id=claim.claim_id,
                        issue_type=IssueType.INVALID_CITATION,
                        explanation=f"evidence {eid} is a passage with no stored excerpt",
                        evidence_required="the retrieved text itself",
                        responsible_agent=claim.originating_agent,
                    )
                )
            if ev.kind is EvidenceKind.CALCULATION and not ev.calculation.strip():
                issues.append(
                    ReviewIssue(
                        claim_id=claim.claim_id,
                        issue_type=IssueType.UNTRACEABLE_NUMBER,
                        explanation=f"evidence {eid} is a calculation with no formula",
                        evidence_required="the formula and its inputs",
                        responsible_agent=claim.originating_agent,
                    )
                )

        # A number in the claim text must be traceable to a calculation or a
        # passage that actually contains that number.
        numbers = _NUMBER_RE.findall(claim.text)
        if numbers:
            haystack = " ".join(
                (index[eid].excerpt + " " + index[eid].calculation)
                for eid in claim.evidence_ids
                if eid in index
            )
            for num in numbers:
                bare = num.replace(",", "")
                if bare not in haystack.replace(",", ""):
                    issues.append(
                        ReviewIssue(
                            claim_id=claim.claim_id,
                            issue_type=IssueType.UNTRACEABLE_NUMBER,
                            explanation=f"figure {num} does not appear in any referenced evidence",
                            evidence_required="a source or calculation containing this figure",
                            responsible_agent=claim.originating_agent,
                        )
                    )
        return issues

    def accept(self, claim: Claim) -> Claim:
        claim.status = ClaimStatus.ACCEPTED
        return claim

    def reject(self, claim: Claim, reason: str = "") -> Claim:
        claim.status = ClaimStatus.REJECTED
        if reason:
            claim.notes = reason
        return claim

    def mark_unresolved(self, claim: Claim, reason: str = "") -> Claim:
        claim.status = ClaimStatus.UNRESOLVED
        if reason:
            claim.notes = reason
        return claim


def find_contradictions(
    claims: list[Claim],
    statuses: tuple[ClaimStatus, ...] = (ClaimStatus.PROPOSED, ClaimStatus.ACCEPTED),
) -> list[ReviewIssue]:
    """Detect two live claims that assert different values for one subject.

    Both proposed and accepted claims are considered, because two workers in the
    same round can disagree before either has been accepted. Rejected and
    unresolved claims are excluded: they are not being asserted.

    This is a deliberately conservative check: it compares claims that share a
    subject phrase and disagree on a number. It is not a semantic entailment
    engine, and it says so.
    """
    issues: list[ReviewIssue] = []
    by_subject: dict[str, list[tuple[Claim, str]]] = {}
    for claim in claims:
        if claim.status not in statuses:
            continue
        numbers = _NUMBER_RE.findall(claim.text)
        if not numbers:
            continue
        subject = _subject_key(claim.text)
        if not subject:
            continue
        for num in numbers:
            by_subject.setdefault(subject, []).append((claim, num.replace(",", "")))

    for subject, entries in by_subject.items():
        values = {v for _, v in entries}
        if len(values) > 1:
            # A single claim can legitimately contain several numbers (two
            # publication years, a range, a before/after pair). A contradiction
            # needs at least two *different* claims disagreeing.
            distinct_claims = {claim.claim_id for claim, _ in entries}
            if len(distinct_claims) < 2:
                continue
            # Flag every claim in the disagreement, not just the first, so each
            # responsible agent is asked to reconcile its own figure.
            for claim, _ in entries:
                issues.append(
                    ReviewIssue(
                        claim_id=claim.claim_id,
                        issue_type=IssueType.CONTRADICTION,
                        explanation=(
                            f"claims about '{subject}' disagree on the value: "
                            + ", ".join(sorted(values))
                        ),
                        evidence_required="one reconciled figure with its source",
                        responsible_agent=claim.originating_agent,
                    )
                )
    return issues


def _subject_key(text: str) -> str:
    """A crude subject extractor: the words before the first number."""
    match = _NUMBER_RE.search(text)
    if not match:
        return ""
    head = text[: match.start()].strip().lower()
    words = [w for w in re.findall(r"[a-z]+", head) if len(w) > 3]
    return " ".join(words[-3:])
