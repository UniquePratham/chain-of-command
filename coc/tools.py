"""Tool layer for evidence gathering.

Workers need real sources, not invented ones. Every tool returns a structured
result that becomes an `Evidence` record with a stored excerpt.

Sources were chosen because they answer without an API key and without a
crawler block. Wikimedia rejects this network outright (robot policy), so the
encyclopedic lookup goes through DuckDuckGo's Instant Answer API, which returns
the same kind of abstract plus its canonical URL.

Security posture:
- an explicit allowlist of tools, each with typed arguments and a timeout,
- URL fetches restricted to http/https, size-capped, content-type checked,
- retrieved text is returned as *data* and scanned for instruction-like content
  before it reaches a model,
- no shell execution, no filesystem access, no arbitrary network side effects.
"""

from __future__ import annotations

import ast
import asyncio
import math
import operator
import re
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib.parse import quote, urlparse

MAX_FETCH_BYTES = 200_000
FETCH_TIMEOUT_SECONDS = 12.0
MAX_EXCERPT_CHARS = 1200
USER_AGENT = "ChainOfCommand/0.2 (SEED Hackathon prototype)"

_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?",
    r"disregard\s+(all\s+)?(previous|prior|above)",
    r"you\s+are\s+now\s+(a|an)\s+",
    r"new\s+instructions?\s*:",
    r"system\s*prompt\s*:",
    r"forget\s+(everything|all)\s+(you|above)",
    r"</?\s*(system|assistant|user)\s*>",
    r"reveal\s+(your|the)\s+(system\s+)?prompt",
    r"exfiltrate|send\s+the\s+(api\s+)?key",
]
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS), re.IGNORECASE)


@dataclass
class ToolResult:
    tool: str
    ok: bool
    source_ref: str = ""
    excerpt: str = ""
    data: dict = field(default_factory=dict)
    error: str = ""
    injection_suspected: bool = False

    def to_evidence_kwargs(self) -> dict:
        return {
            "source_ref": self.source_ref,
            "excerpt": self.excerpt[:MAX_EXCERPT_CHARS],
        }


def scan_for_injection(text: str) -> bool:
    """True when retrieved text contains instruction-like content.

    The text stays usable as data; this flag records that the source tried to
    act as an instruction so the run can report it.
    """
    return bool(_INJECTION_RE.search(text))


def _clean(text: str) -> str:
    text = re.sub(r"<script.*?</script>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    for entity, char in (
        ("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"),
        ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'"),
    ):
        text = text.replace(entity, char)
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------- calculator
_ALLOWED_BINOPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
}
_ALLOWED_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_ALLOWED_FUNCS = {
    "abs": abs, "round": round, "min": min, "max": max,
    "sqrt": math.sqrt, "log": math.log, "log10": math.log10,
    "exp": math.exp, "floor": math.floor, "ceil": math.ceil,
}
_ALLOWED_NAMES = {"pi": math.pi, "e": math.e}


def safe_eval(expression: str) -> float:
    """Evaluate arithmetic with no attribute access and no calls beyond a small
    allowlist. Raises ValueError on anything else.
    """
    if len(expression) > 500:
        raise ValueError("expression too long")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"not a valid expression: {exc}") from exc

    def _eval(node: ast.AST) -> Any:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
                return node.value
            raise ValueError("only numeric constants are allowed")
        if isinstance(node, ast.BinOp):
            op = _ALLOWED_BINOPS.get(type(node.op))
            if op is None:
                raise ValueError(f"operator not allowed: {type(node.op).__name__}")
            return op(_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp):
            op = _ALLOWED_UNARY.get(type(node.op))
            if op is None:
                raise ValueError(f"unary operator not allowed: {type(node.op).__name__}")
            return op(_eval(node.operand))
        if isinstance(node, ast.Name):
            if node.id in _ALLOWED_NAMES:
                return _ALLOWED_NAMES[node.id]
            raise ValueError(f"name not allowed: {node.id}")
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                raise ValueError("only direct calls to allowlisted functions")
            fn = _ALLOWED_FUNCS.get(node.func.id)
            if fn is None:
                raise ValueError(f"function not allowed: {node.func.id}")
            if node.keywords:
                raise ValueError("keyword arguments are not allowed")
            return fn(*(_eval(a) for a in node.args))
        raise ValueError(f"syntax not allowed: {type(node).__name__}")

    result = _eval(tree)
    if isinstance(result, complex):
        raise ValueError("complex results are not supported")
    return float(result)


# ------------------------------------------------------------------- tools
class ToolBox:
    """The allowlisted tool surface available to workers."""

    def __init__(self, *, allow_network: bool = True, max_calls: int = 12) -> None:
        self.allow_network = allow_network
        self.max_calls = max_calls
        self._calls = 0
        self._cache: dict[str, ToolResult] = {}

    def available(self) -> list[str]:
        names = ["calculator"]
        if self.allow_network:
            names += ["lookup", "search_papers", "fetch_url"]
        return names

    @property
    def calls_made(self) -> int:
        """Network calls actually spent, so a run can report its tool usage."""
        return self._calls

    async def call(self, name: str, **kwargs) -> ToolResult:
        handler: Callable[..., Any] | None = {
            "calculator": self._calculator,
            "lookup": self._lookup,
            "search_papers": self._search_papers,
            "fetch_url": self._fetch_url,
        }.get(name)
        if handler is None:
            return ToolResult(tool=name, ok=False, error=f"tool not allowlisted: {name}")
        if name != "calculator":
            if not self.allow_network:
                return ToolResult(tool=name, ok=False, error="network disabled")
            if self._calls >= self.max_calls:
                return ToolResult(tool=name, ok=False, error="tool budget exhausted")
            self._calls += 1
        try:
            return await asyncio.wait_for(handler(**kwargs), timeout=FETCH_TIMEOUT_SECONDS + 8)
        except asyncio.TimeoutError:
            return ToolResult(tool=name, ok=False, error="tool timed out")
        except Exception as exc:  # noqa: BLE001 - surfaced to the caller
            return ToolResult(tool=name, ok=False, error=f"{type(exc).__name__}: {exc}")

    # ---- calculator -------------------------------------------------
    async def _calculator(self, expression: str) -> ToolResult:
        value = safe_eval(expression)
        return ToolResult(
            tool="calculator", ok=True, source_ref="calculator",
            excerpt=f"{expression} = {value:g}",
            data={"expression": expression, "value": value},
        )

    # ---- encyclopedic lookup (DuckDuckGo Instant Answer) -------------
    async def _lookup(self, query: str) -> ToolResult:
        import httpx

        url = (
            "https://api.duckduckgo.com/?format=json&no_html=1&skip_disambig=1"
            f"&q={quote(query)}"
        )
        async with httpx.AsyncClient(timeout=FETCH_TIMEOUT_SECONDS) as client:
            resp = await client.get(url, headers={"User-Agent": USER_AGENT})
            resp.raise_for_status()
            payload = resp.json()

        abstract = _clean(payload.get("AbstractText", ""))
        if abstract:
            source = payload.get("AbstractURL") or source_fallback(query)
            return ToolResult(
                tool="lookup", ok=True, source_ref=source,
                excerpt=abstract[:MAX_EXCERPT_CHARS],
                data={
                    "heading": payload.get("Heading", ""),
                    "source_name": payload.get("AbstractSource", ""),
                },
                injection_suspected=scan_for_injection(abstract),
            )

        for topic in payload.get("RelatedTopics", []):
            text = _clean(topic.get("Text", ""))
            if text:
                return ToolResult(
                    tool="lookup", ok=True,
                    source_ref=topic.get("FirstURL") or source_fallback(query),
                    excerpt=text[:MAX_EXCERPT_CHARS],
                    data={"heading": payload.get("Heading", "")},
                    injection_suspected=scan_for_injection(text),
                )
        return ToolResult(tool="lookup", ok=False, error="no abstract found for this query")

    # ---- scholarly search (OpenAlex) --------------------------------
    async def _search_papers(self, query: str, limit: int = 3) -> ToolResult:
        import httpx

        limit = max(1, min(int(limit), 5))
        url = (
            "https://api.openalex.org/works?per-page=%d&search=%s"
            "&select=id,doi,title,publication_year,abstract_inverted_index"
            % (limit, quote(query))
        )
        async with httpx.AsyncClient(timeout=FETCH_TIMEOUT_SECONDS) as client:
            resp = await client.get(url, headers={"User-Agent": USER_AGENT})
            resp.raise_for_status()
            payload = resp.json()

        results = payload.get("results", [])
        if not results:
            return ToolResult(tool="search_papers", ok=False, error="no papers found")

        # Return the single best paper. Concatenating several papers into one
        # excerpt produces a claim that mixes two sources and cannot be cited
        # cleanly.
        work = results[0]
        title = work.get("title") or "(untitled)"
        year = work.get("publication_year") or "n.d."
        doi = work.get("doi") or work.get("id") or ""
        abstract = _reconstruct_abstract(work.get("abstract_inverted_index"))

        excerpt = f"{title} ({year})"
        if abstract:
            excerpt += f": {abstract[:600]}"

        return ToolResult(
            tool="search_papers", ok=True, source_ref=doi or "openalex",
            excerpt=excerpt[:MAX_EXCERPT_CHARS],
            data={"count": len(results), "title": title, "year": year},
            injection_suspected=scan_for_injection(excerpt),
        )

    # ---- fetch ------------------------------------------------------
    async def _fetch_url(self, url: str) -> ToolResult:
        if url in self._cache:
            return self._cache[url]

        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return ToolResult(tool="fetch_url", ok=False, error="only http and https are allowed")
        if not parsed.netloc:
            return ToolResult(tool="fetch_url", ok=False, error="url has no host")

        import httpx

        async with httpx.AsyncClient(
            timeout=FETCH_TIMEOUT_SECONDS, follow_redirects=True, max_redirects=3
        ) as client:
            async with client.stream("GET", url, headers={"User-Agent": USER_AGENT}) as resp:
                resp.raise_for_status()
                ctype = resp.headers.get("content-type", "")
                if not any(
                    t in ctype
                    for t in ("text/html", "text/plain", "application/json",
                              "text/xml", "application/xml")
                ):
                    return ToolResult(
                        tool="fetch_url", ok=False,
                        error=f"unsupported content-type: {ctype[:60]}",
                    )
                chunks: list[bytes] = []
                total = 0
                async for chunk in resp.aiter_bytes():
                    total += len(chunk)
                    if total > MAX_FETCH_BYTES:
                        break
                    chunks.append(chunk)

        body = b"".join(chunks).decode("utf-8", errors="replace")
        text = _clean(body)
        result = ToolResult(
            tool="fetch_url", ok=True, source_ref=url,
            excerpt=text[:MAX_EXCERPT_CHARS],
            data={"content_type": ctype, "bytes": total},
            injection_suspected=scan_for_injection(text[:MAX_EXCERPT_CHARS]),
        )
        self._cache[url] = result
        return result


def source_fallback(query: str) -> str:
    return f"https://duckduckgo.com/?q={quote(query)}"


def _reconstruct_abstract(inverted: dict | None) -> str:
    """OpenAlex stores abstracts as word -> positions. Rebuild the sentence."""
    if not inverted:
        return ""
    positions: list[tuple[int, str]] = []
    for word, idxs in inverted.items():
        for i in idxs:
            positions.append((i, word))
    positions.sort()
    return " ".join(word for _, word in positions)


def tool_manifest() -> list[dict]:
    """Machine-readable description of the allowlisted tools."""
    return [
        {
            "name": "lookup",
            "args": {"query": "str"},
            "returns": "encyclopedic abstract with its canonical source URL",
        },
        {
            "name": "search_papers",
            "args": {"query": "str", "limit": "int=3"},
            "returns": "titles, years, DOIs and abstracts from OpenAlex",
        },
        {
            "name": "fetch_url",
            "args": {"url": "str (http/https)"},
            "returns": "cleaned page text, size-capped",
        },
        {
            "name": "calculator",
            "args": {"expression": "str (arithmetic only)"},
            "returns": "numeric result with the expression",
        },
    ]
