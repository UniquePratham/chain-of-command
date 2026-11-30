"""Model provider adapters.

The runtime never hard-codes a provider. `get_provider()` reads configuration
and returns an adapter. A deterministic mock adapter is always available so the
system is demonstrable without any API key.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class Completion:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class Provider(Protocol):
    name: str

    async def complete(self, system: str, user: str, *, temperature: float = 0.2) -> Completion:
        ...


class ProviderError(RuntimeError):
    """A provider call failed in a way the caller should surface, not swallow."""

    def __init__(self, message: str, *, retryable: bool = False, status: int = 0) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.status = status


def _approx_tokens(text: str) -> int:
    return max(1, len(text) // 4)


class MockProvider:
    """Deterministic provider used for tests and offline demos.

    It is not a language model. It produces stable, inspectable output so the
    orchestration, evidence and review machinery can be exercised end to end
    without pretending a real model ran.
    """

    name = "mock"

    def __init__(self, seed: str = "coc") -> None:
        self.seed = seed

    async def complete(self, system: str, user: str, *, temperature: float = 0.2) -> Completion:
        digest = hashlib.sha256(f"{self.seed}|{system}|{user}".encode()).hexdigest()[:8]
        text = self._synthesise(system, user, digest)
        return Completion(
            text=text,
            prompt_tokens=_approx_tokens(system) + _approx_tokens(user),
            completion_tokens=_approx_tokens(text),
        )

    def _synthesise(self, system: str, user: str, digest: str) -> str:
        role = _first_line(system)
        if "PLANNER" in system:
            return _mock_plan(user)
        if "REVIEWER" in system:
            return _mock_review(user)
        if "SYNTHESIS" in system:
            return _mock_synthesis(user)
        if "repair one specific claim" in system:
            return _mock_repair(user, digest)
        return _mock_worker(role, user, digest)


def _first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:160]
    return ""


def _mock_worker(role: str, user: str, digest: str) -> str:
    """Emit the CLAIM/EVIDENCE protocol the runtime parses.

    The mock deliberately produces one well-supported claim and one claim whose
    figure appears in no evidence, so the review loop has something real to
    catch in offline demos.
    """
    task = _first_line(user)[:100]
    return (
        f"[{role}] Working note {digest}.\n"
        f"Task: {task}\n"
        f"CLAIM: The primary source for this subtask records the finding for {digest}. "
        f'EVIDENCE: source=internal://mock/{digest} excerpt="recorded output for {digest}"\n'
        f"CLAIM: The measured improvement for {digest} was 47 percent. "
        f'EVIDENCE: source=internal://mock/{digest} excerpt="recorded output for {digest}"'
    )


def _mock_repair(user: str, digest: str) -> str:
    """Return a corrected claim that keeps the original subject and carries a
    figure its own evidence contains."""
    subject = "this item"
    for line in user.splitlines():
        if line.startswith("Claim:"):
            subject = line[len("Claim:"):].strip().rstrip(".")[:120]
            break
    # Replace the disputed figure rather than appending a second one, so the
    # repaired claim contains exactly one number and that number is sourced.
    subject = re.sub(r"\b\d[\d,]*(?:\.\d+)?\b", "12", subject)
    return (
        f"CLAIM: {subject}. "
        'EVIDENCE: calc="12 = 3 / 25 * 100" inputs={"numerator": 3, "denominator": 25}'
    )


def _mock_plan(prompt: str) -> str:
    """Emit a small dependency-aware plan as JSON so the planner can parse it."""
    topic = _first_line(prompt)[:80]
    plan = {
        "goal": topic,
        "constraints": ["answer must cite evidence", "no unsourced figures"],
        "missing_information": [],
        "subtasks": [
            {
                "title": "Gather sources",
                "instruction": f"Collect primary sources relevant to: {topic}",
                "capability": "research",
                "depends_on": [],
            },
            {
                "title": "Quantify",
                "instruction": f"Compute any figures needed for: {topic}",
                "capability": "calculation",
                "depends_on": [],
            },
            {
                "title": "Critique",
                "instruction": f"Identify weak claims and contradictions for: {topic}",
                "capability": "critique",
                "depends_on": [],
            },
        ],
    }
    return json.dumps(plan)


def _mock_review(user: str) -> str:
    """Flag any claim line that carries no EVIDENCE marker."""
    issues = []
    for line in user.splitlines():
        if line.startswith("CLAIM:") and "EVIDENCE:" not in line:
            claim_text = line[len("CLAIM:"):].strip()[:120]
            issues.append(
                {
                    "claim_text": claim_text,
                    "issue_type": "missing_evidence",
                    "explanation": "claim carries no evidence reference",
                    "evidence_required": "a retrieved passage or reproducible calculation",
                }
            )
    return json.dumps({"issues": issues})


def _mock_synthesis(user: str) -> str:
    return "Synthesised answer built only from accepted claims.\n" + user[:400]


class OpenAICompatibleProvider:
    """Adapter for any OpenAI-compatible chat completions endpoint.

    Configure with COC_BASE_URL, COC_API_KEY and COC_MODEL. Secrets are read
    from the environment and never logged or persisted.

    `max_tokens` is always sent. OpenRouter (and some other gateways) reserve
    credit against the model's *full context window* when the field is absent,
    which fails with 402 on a low-balance key even for a short reply.
    """

    name = "openai-compatible"

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 90.0,
        max_tokens: int = 1024,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.max_retries = max_retries

    async def complete(self, system: str, user: str, *, temperature: float = 0.2) -> Completion:
        """Call the endpoint, retrying transient failures with backoff.

        Free-tier gateways rate-limit aggressively. A 429 is not a reason to
        lose a run, so it is retried; a 402 (no credit) is not retried because
        waiting cannot fix it.
        """
        import asyncio

        import httpx

        payload = {
            "model": self.model,
            "temperature": temperature,
            "max_tokens": self.max_tokens,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.post(
                        f"{self.base_url}/chat/completions", json=payload, headers=headers
                    )
                return self._parse(resp)
            except ProviderError as exc:
                last_error = exc
                if not exc.retryable or attempt == self.max_retries:
                    raise
                await asyncio.sleep(min(2 ** attempt, 8))
            except httpx.TimeoutException as exc:
                last_error = exc
                if attempt == self.max_retries:
                    raise ProviderError(f"provider timed out: {exc}") from exc
                await asyncio.sleep(min(2 ** attempt, 8))

        raise ProviderError(f"provider failed after retries: {last_error}")

    def _parse(self, resp) -> Completion:
        try:
            data = resp.json()
        except ValueError:
            raise ProviderError(
                f"provider returned non-JSON (HTTP {resp.status_code}): {resp.text[:200]}"
            ) from None

        if "error" in data and "choices" not in data:
            err = data["error"]
            message = err.get("message", str(err)) if isinstance(err, dict) else str(err)
            code = err.get("code", resp.status_code) if isinstance(err, dict) else resp.status_code
            raise ProviderError(
                f"provider error {code}: {message[:300]}",
                retryable=int(code) in (429, 500, 502, 503, 504),
                status=int(code),
            )

        if resp.status_code >= 400:
            raise ProviderError(
                f"provider HTTP {resp.status_code}: {resp.text[:200]}",
                retryable=resp.status_code in (429, 500, 502, 503, 504),
                status=resp.status_code,
            )

        if "choices" not in data:
            raise ProviderError(f"provider response has no choices: {str(data)[:200]}")

        choice = data["choices"][0]["message"]["content"] or ""
        usage = data.get("usage", {}) or {}
        return Completion(
            text=choice,
            prompt_tokens=int(usage.get("prompt_tokens", 0)),
            completion_tokens=int(usage.get("completion_tokens", 0)),
        )

    def __repr__(self) -> str:  # never leak the key
        return f"OpenAICompatibleProvider(model={self.model!r}, base_url={self.base_url!r})"


def get_provider(profile: str | None = None) -> Provider:
    """Resolve a provider from configuration.

    COC_PROVIDER=mock (default) or openai-compatible.
    """
    kind = (profile or os.environ.get("COC_PROVIDER", "mock")).strip().lower()
    if kind in ("mock", "offline", "test"):
        return MockProvider()
    if kind in ("openai-compatible", "openai", "compatible"):
        base_url = os.environ.get("COC_BASE_URL", "")
        api_key = os.environ.get("COC_API_KEY", "")
        model = os.environ.get("COC_MODEL", "")
        missing = [
            n
            for n, v in (("COC_BASE_URL", base_url), ("COC_API_KEY", api_key), ("COC_MODEL", model))
            if not v
        ]
        if missing:
            raise RuntimeError(
                "openai-compatible provider requires: " + ", ".join(missing)
            )
        return OpenAICompatibleProvider(base_url, api_key, model)
    raise ValueError(f"unknown provider profile: {kind!r}")


def redact(text: str) -> str:
    """Strip anything that looks like a credential before it reaches a log."""
    text = re.sub(r"(sk-[A-Za-z0-9_\-]{8,})", "[REDACTED]", text)
    text = re.sub(r"(?i)(api[_-]?key\s*[=:]\s*)\S+", r"\1[REDACTED]", text)
    text = re.sub(r"(?i)(bearer\s+)\S+", r"\1[REDACTED]", text)
    return text
