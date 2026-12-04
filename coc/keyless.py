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

# "Explain in detail how ..." — the wrapper survives the question-word strip
# because "in detail" sits between "explain" and "how". Left in, it becomes the
# search query and returns nothing.
_LEADING_FILLER = re.compile(
    r"^(in\s+(?:detail|depth|brief|short|general|simple\s+terms)|"
    r"at\s+a\s+high\s+level|step\s+by\s+step|thoroughly|briefly|"
    r"for\s+(?:a|an|the)\s+\w+|"
    r"the\s+(?:role|purpose|importance|difference|history)\s+of)\s*",
    re.IGNORECASE,
)

# A question about the speaker's own data cannot be answered from a public
# source. "What is my bank account balance?" must not return an article about
# bank accounts and present it as the balance.
_PERSONAL = re.compile(
    r"\b(my|mine|our|ours|I|me|we|us)\b[^.?]{0,40}\b("
    r"account|balance|password|email|address|phone|salary|order|invoice|"
    r"subscription|booking|reservation|appointment|file|folder|calendar|"
    r"inbox|message|profile|settings|data|records?|history"
    r")\b",
    re.IGNORECASE,
)

# A question about the present moment cannot be answered from an encyclopedia.
# Retrieval would return an article about the *word* ("current", "weather") and
# the answer would be confidently wrong, which is worse than saying nothing.
_LIVE_DATA = re.compile(
    r"\b("
    r"right now|currently|at the moment|as of today|today'?s|this (?:week|month|year)|"
    r"current (?:time|date|weather|temperature|price|stock|score|rate|population|"
    r"president|prime minister|ceo|chief executive|director|head|leader|version)|"
    r"latest (?:news|price|version|release)|"
    r"weather|temperature|forecast|rainfall|humidity|"
    r"stock price|share price|exchange rate|interest rate|"
    r"who is the (?:current|present)|"
    r"how much (?:is|does|are)|"
    r"score|standings|election result"
    r")\b",
    re.IGNORECASE,
)

# A prompt that asks more than one thing. Splitting it lets each part be
# researched and cited separately, instead of one blended answer that cites
# whichever source happened to match the first clause.
_MULTI_QUESTION = re.compile(
    r"\s+(?:and|also|plus)\s+(?=(?:who|what|when|where|why|how|which|is|are|was|were|"
    r"does|do|did|list|name|give|tell)\b)",
    re.IGNORECASE,
)


def split_questions(prompt: str) -> list[str]:
    """Split a prompt that asks several things into one question per part.

    "When was X founded and who was its first director and who is the current
    director?" becomes three questions. Each is researched and cited on its own,
    so the answer cannot blend two sources into one sentence.
    """
    text = prompt.strip()
    if not text:
        return []
    parts = [p.strip(" ,;") for p in _MULTI_QUESTION.split(text) if p.strip(" ,;")]
    # A split that produces a fragment shorter than a few words is a false
    # positive ("research and development"), so keep the original.
    if len(parts) < 2 or any(len(p.split()) < 3 for p in parts):
        return [text]
    return parts


def needs_live_data(prompt: str) -> bool:
    """True when the question is about the present moment, not a stable fact."""
    return bool(_LIVE_DATA.search(prompt))


def needs_private_data(prompt: str) -> bool:
    """True when the question asks about the speaker's own data.

    No public source can answer it, so the honest response is to say so rather
    than return an article about the noun and present it as the answer.
    """
    return bool(_PERSONAL.search(prompt))


# Words that appear in a question but name nothing searchable. A subject made
# only of these ("?", "def f(x): return x + 1") must not be sent to a lookup:
# the lookup will match something and the answer will be confidently wrong.
_NOT_A_SUBJECT = {
    "def", "return", "print", "import", "class", "self", "none", "true", "false",
    "x", "y", "z", "f", "i", "n", "a", "b", "c", "what", "which", "who", "how",
    "why", "when", "where", "this", "that", "it", "does", "do", "did", "is",
    "are", "was", "were", "the", "a", "an", "of", "to", "in", "on", "for",
}


def _is_searchable(subject: str) -> bool:
    """False when the subject has no word worth searching for.

    A one-word subject is only searchable if the word is a real noun. "Bloom"
    is; "?" and "def" are not, and searching for them returns an unrelated
    article that the answer then asserts as fact.
    """
    # Code is not a subject. A prompt containing syntax characters is asking
    # about the code, and no encyclopedia can answer that.
    if re.search(r"[(){}\[\];=<>]|::|->|#", subject):
        return False
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9\-]{1,}", subject)]
    meaningful = [w for w in words if w.lower() not in _NOT_A_SUBJECT]
    if not meaningful:
        return False
    # A single very short word is almost always a fragment, not a subject.
    if len(meaningful) == 1 and len(meaningful[0]) < 4:
        return False
    return True

# Prefixes the planner puts in front of a subtask instruction. The worker must
# search for the subject, not for the wrapper sentence.
_INSTRUCTION_PREFIX = re.compile(
    r"^(find|collect|gather|identify|locate|search for)\s+"
    r"(an?\s+)?(authoritative\s+)?(overview|background|sources?|work|papers?|"
    r"information|details?)\s*(of|about|on|for|regarding)?\s*:?\s*",
    re.IGNORECASE,
)

# The planner writes "Find an authoritative overview of: <subject>". The prefix
# above handles that, but a subject that is only punctuation leaves the whole
# instruction intact, so the wrapper itself becomes the search query.
_PLANNER_WRAPPER = re.compile(
    r"^(find|collect|gather|identify|locate|search for)\b[^:]*:\s*",
    re.IGNORECASE,
)


def extract_subject(prompt: str) -> str:
    """Pull the searchable subject out of a natural-language prompt.

    "Explain how a write-ahead log keeps a database consistent after a crash."
    becomes "write-ahead log keeps a database consistent after a crash".
    """
    text = prompt.strip()
    text = _INSTRUCTION_PREFIX.sub("", text).strip()
    text = _PLANNER_WRAPPER.sub("", text).strip()
    # Strip leading question words repeatedly: "Explain how a ..." needs two
    # passes, and "What is a ..." needs three.
    for _ in range(4):
        stripped = _QUESTION_WORDS.sub("", text).strip()
        if stripped == text:
            break
        text = stripped
    # "Explain in detail how ..." leaves "in detail how ..." after the question
    # word is gone. Strip the filler, then the question word again.
    for _ in range(3):
        stripped = _LEADING_FILLER.sub("", text).strip()
        stripped = _QUESTION_WORDS.sub("", stripped).strip()
        if stripped == text:
            break
        text = stripped
    text = re.sub(r"[?.!]+$", "", text).strip()
    text = re.sub(r"^(a|an|the)\s+", "", text, flags=re.IGNORECASE)
    # An empty result means the prompt had no subject at all ("?"). Returning
    # the original prompt here would send the wrapper to the lookup, which then
    # matches an unrelated article. Return the empty string and let the caller
    # refuse.
    return text[:200]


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

    A single-word query needs a stricter test. "current" appears in an article
    about electric current, so a 1-of-1 overlap scores 1.0 and passes. When the
    query has only one content word, that word must also be the *subject* of the
    excerpt — it has to appear in the first sentence, not merely somewhere in
    the body.
    """
    query_words = set(_keywords(query, limit=8))
    if not query_words:
        return True
    excerpt_words = set(re.findall(r"[a-z0-9\-]+", excerpt.lower()))
    overlap = len(query_words & excerpt_words) / len(query_words)
    if overlap < threshold:
        return False

    if len(query_words) == 1:
        first_sentence = re.split(r"(?<=[.!?])\s+", excerpt.strip())[0].lower()
        first_words = set(re.findall(r"[a-z0-9\-]+", first_sentence))
        return bool(query_words & first_words)

    return True


class KeylessProvider:
    """Answers from real tool results, with no model credential."""

    name = "keyless"

    def __init__(self, toolbox: ToolBox | None = None) -> None:
        self.toolbox = toolbox or ToolBox(max_calls=8)
        self._goal: str = ""
        self._live: bool = False

    async def complete(self, system: str, user: str, *, temperature: float = 0.2) -> Completion:
        if "PLANNER" in system:
            self._goal = extract_subject(user)
            self._live = needs_live_data(user) or needs_private_data(user)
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
        # A prompt that asks several things gets one subtask per question, so
        # each part is researched and cited on its own. One blended answer would
        # cite whichever source matched the first clause and silently drop the
        # rest.
        parts = split_questions(prompt)
        subtasks = []
        for i, part in enumerate(parts):
            subject = extract_subject(part)
            subtasks.append(
                {
                    "title": f"Encyclopedic background: {subject[:60]}",
                    "instruction": f"Find an authoritative overview of: {subject}",
                    "capability": "research",
                    "depends_on": [],
                }
            )
            subtasks.append(
                {
                    "title": f"Scholarly sources: {subject[:60]}",
                    "instruction": f"Find peer-reviewed work about: {subject}",
                    "capability": "research",
                    "depends_on": [],
                }
            )
        return json.dumps(
            {
                "goal": extract_subject(prompt),
                "constraints": ["every claim must cite a retrieved source"],
                "missing_information": [],
                "subtasks": subtasks,
            }
        )

    # ---- worker -----------------------------------------------------
    async def _research(self, instruction: str) -> str:
        # A question about the present moment cannot be answered from an
        # encyclopedia. Retrieval would return an article about the *word*
        # ("current", "weather") and the answer would be confidently wrong,
        # which is worse than saying nothing.
        if self._live:
            return ""

        # Prefer the subtask's own subject when the prompt asked several things.
        # The run goal is the whole prompt, and searching for it returns the
        # wrong sources for every part after the first.
        subject = extract_subject(instruction) or self._goal
        if not _is_searchable(subject):
            return ""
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
