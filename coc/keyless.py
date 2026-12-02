"""Keyless provider.

The submission rules are explicit: the MCP endpoint must open with no login, no
password, no API key and no token. That means the server cannot depend on a
model credential the judge does not have.

This provider answers arbitrary prompts with no key by doing real work:

1. It extracts the subject of the prompt.
2. It calls the same allowlisted tools the workers use (encyclopedic lookup,
   scholarly search, calculator) to gather genuine sources.
3. It composes an answer from what those tools returned, with a citation for
   every statement.

It is not a language model, and it does not pretend to be. Every sentence it
emits is traceable to a tool result, which is exactly the property the project
is about. When a tool returns nothing, the answer says so instead of inventing
content.
"""

from __future__ import annotations

import json
import re

from .providers import Completion
from .tools import ToolBox, ToolResult

_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "of", "to", "in", "on", "for", "and", "or", "that", "this", "it", "its",
    "as", "by", "with", "from", "at", "which", "can", "will", "has", "have",
    "had", "not", "but", "also", "such", "used", "use", "using", "how", "why",
    "what", "when", "where", "does", "do", "did", "explain", "describe",
    "compare", "summarise", "summarize", "plan", "estimate", "tell", "me",
    "about", "give", "list", "find", "make", "build", "write", "please",
    "two", "three", "four", "one", "approaches", "approach", "methods",
    "method", "ways", "way", "different", "various", "best", "better", "good",
    "between", "versus", "vs", "keep", "keeps", "speed", "speeds", "up",
    "after", "before", "during", "into", "over", "under", "more", "most",
}

_QUESTION_WORDS = re.compile(
    r"^(explain|describe|compare|summarise|summarize|plan|estimate|tell|list|find|"
    r"what|why|how|when|where|which|who|is|are|was|were|does|do|did)\b[\s:,-]*",
    re.IGNORECASE,
)

# Prefixes the planner puts in front of a subtask instruction. The worker must
# search for the subject, not for the wrapper sentence.
_INSTRUCTION_PREFIX = re.compile(
    r"^(find|collect|gather|identify|locate|search for)\s+"
    r"(an?\s+)?(authoritative\s+)?(overview|background|sources?|work|papers?|"
    r"information|details?)\s*(of|about|on|for|regarding)?\s*:?\s*",
    re.IGNORECASE,
)


def extract_subject(prompt: str) -> str:
    """Pull the searchable subject out of a natural-language prompt.

    "Explain how a write-ahead log keeps a database consistent after a crash."
    becomes "write-ahead log keeps a database consistent after a crash".
    """
    text = prompt.strip()
    text = _INSTRUCTION_PREFIX.sub("", text).strip()
    # Strip leading question words repeatedly: "Explain how a ..." needs two
    # passes, and "What is a ..." needs three.
    for _ in range(4):
        stripped = _QUESTION_WORDS.sub("", text).strip()
        if stripped == text:
            break
        text = stripped
    text = re.sub(r"[?.!]+$", "", text).strip()
    text = re.sub(r"^(a|an|the)\s+", "", text, flags=re.IGNORECASE)
    return text[:200] if text else prompt[:200]


def _keywords(text: str, limit: int = 6) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", text)
    seen: list[str] = []
    for word in words:
        low = word.lower()
        if low in _STOPWORDS or low in seen:
            continue
        seen.append(low)
        if len(seen) >= limit:
            break
    return seen


def _query_variants(subject: str) -> list[str]:
    """Progressively shorter queries, most specific first.

    A long phrase often returns nothing from an encyclopedic lookup while its
    head terms return the right article, so try the full phrase, then the first
    four words, then the leading keywords, then the single most distinctive
    keyword.
    """
    variants = [subject]
    words = subject.split()
    if len(words) > 4:
        variants.append(" ".join(words[:4]))
    if len(words) > 2:
        variants.append(" ".join(words[:2]))

    keys = _keywords(subject, limit=4)
    if keys:
        variants.append(" ".join(keys[:3]))
        variants.append(" ".join(keys[:2]))
        variants.append(keys[0])

    out: list[str] = []
    for v in variants:
        v = v.strip()
        if v and v not in out:
            out.append(v)
    return out


def _is_relevant(query: str, excerpt: str, threshold: float = 0.34) -> bool:
    """Reject a result that shares almost nothing with the query.

    A short query like "two" can match an unrelated article. Requiring a share
    of the query's content words to appear in the result keeps a wrong source
    out of the answer, which matters more than always returning something.
    """
    query_words = set(_keywords(query, limit=8))
    if not query_words:
        return True
    excerpt_words = set(re.findall(r"[a-z0-9\-]+", excerpt.lower()))
    overlap = len(query_words & excerpt_words) / len(query_words)
    return overlap >= threshold


class KeylessProvider:
    """Answers from real tool results, with no model credential."""

    name = "keyless"

    def __init__(self, toolbox: ToolBox | None = None) -> None:
        self.toolbox = toolbox or ToolBox(max_calls=8)
        self._goal: str = ""

    async def complete(self, system: str, user: str, *, temperature: float = 0.2) -> Completion:
        if "PLANNER" in system:
            self._goal = extract_subject(user)
            return Completion(text=self._plan(user), prompt_tokens=0, completion_tokens=0)
        if "REVIEWER" in system:
            return Completion(text=json.dumps({"issues": []}), prompt_tokens=0, completion_tokens=0)
        if "SYNTHESIS" in system:
            return Completion(text=self._synthesise(user), prompt_tokens=0, completion_tokens=0)
        if "repair one specific claim" in system:
            return Completion(text="", prompt_tokens=0, completion_tokens=0)
        return Completion(
            text=await self._research(user), prompt_tokens=0, completion_tokens=0
        )

    # ---- planner ----------------------------------------------------
    def _plan(self, prompt: str) -> str:
        subject = extract_subject(prompt)
        return json.dumps(
            {
                "goal": subject,
                "constraints": ["every claim must cite a retrieved source"],
                "missing_information": [],
                "subtasks": [
                    {
                        "title": "Encyclopedic background",
                        "instruction": f"Find an authoritative overview of: {subject}",
                        "capability": "research",
                        "depends_on": [],
                    },
                    {
                        "title": "Scholarly sources",
                        "instruction": f"Find peer-reviewed work about: {subject}",
                        "capability": "research",
                        "depends_on": [],
                    },
                ],
            }
        )

    # ---- worker -----------------------------------------------------
    async def _research(self, instruction: str) -> str:
        # Prefer the run's goal: the instruction is a wrapper written by the
        # planner, and searching for the wrapper returns the wrong sources.
        subject = self._goal or extract_subject(instruction)
        lines: list[str] = []

        # Try the full subject first, then a keyword-reduced form. A long
        # natural-language phrase often returns nothing from an encyclopedic
        # lookup, while its head terms return the right article.
        #
        # Relevance is judged against the query that actually retrieved the
        # result, not the full subject. A compound subject like "Bloom filters
        # and cuckoo filters for a cache layer" shares too few words with a
        # correct article about Bloom filters, so checking the subject rejects
        # the right source. Every variant is derived from the subject, and the
        # loop runs most-specific-first, so the narrowest query that works wins.
        for query in _query_variants(subject):
            overview = await self.toolbox.call("lookup", query=query)
            if overview.ok and overview.excerpt and _is_relevant(query, overview.excerpt):
                lines.append(_claim_from(overview, subject))
                break

        for query in _query_variants(subject):
            papers = await self.toolbox.call("search_papers", query=query, limit=2)
            if papers.ok and papers.excerpt and _is_relevant(query, papers.excerpt):
                lines.append(_claim_from(papers, subject))
                break

        if not lines:
            # Nothing retrieved: say so rather than inventing a claim.
            return ""
        return "\n".join(lines)

    # ---- synthesis --------------------------------------------------
    def _synthesise(self, user: str) -> str:
        """Compose the answer from the accepted claim lines supplied."""
        claims = re.findall(r"^- (.+?)(?: \[\d+\].*)?$", user, re.MULTILINE)
        if not claims:
            return ""
        parts = []
        for i, claim in enumerate(claims, 1):
            parts.append(f"{claim.strip()} [{i}]")
        return " ".join(parts)


def _claim_from(result: ToolResult, subject: str) -> str:
    """Turn a tool result into one CLAIM/EVIDENCE line."""
    excerpt = result.excerpt.strip()
    # Keep the first two sentences: enough to be substantive, short enough to
    # stay inside the claim text limit.
    sentences = re.split(r"(?<=[.!?])\s+", excerpt)
    body = " ".join(sentences[:2]).strip()
    if not body:
        body = excerpt[:300]
    body = body.replace('"', "'")
    return (
        f"CLAIM: {body} "
        f'EVIDENCE: source={result.source_ref} excerpt="{body[:400]}"'
    )
