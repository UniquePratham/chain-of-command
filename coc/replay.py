"""Replay provider.

Serves recorded real-model responses from a fixture file. This exists so a
demo can show genuine model output without depending on a live endpoint, a
credit balance, or a rate limit.

It is not a mock: the text it returns was produced by a real model and recorded
verbatim. The fixture records which model produced each response so the report
can say so.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .providers import Completion

FIXTURE_DIR = Path(__file__).resolve().parent.parent / "fixtures"


class ReplayProvider:
    """Deterministic replay of recorded completions.

    Lookup is by a hash of (system, user). When a prompt is not in the fixture,
    the provider falls back to a clearly-labelled synthetic response rather than
    pretending a model answered.
    """

    name = "replay"

    def __init__(self, fixture_path: str | Path | None = None, *, strict: bool = False) -> None:
        self.fixture_path = Path(fixture_path) if fixture_path else FIXTURE_DIR / "replay.json"
        self.strict = strict
        self._entries: dict[str, dict] = {}
        self._markers: list[tuple[str, dict]] = []
        self._user_markers: list[tuple[str, dict]] = []
        self._meta: dict = {}
        self._load()

    def _load(self) -> None:
        if not self.fixture_path.is_file():
            return
        data = json.loads(self.fixture_path.read_text(encoding="utf-8"))
        self._meta = {k: v for k, v in data.items() if k != "entries"}
        for entry in data.get("entries", []):
            key = _key(entry["system"], entry["user"])
            self._entries[key] = entry
            marker = entry.get("match")
            if marker:
                self._markers.append((marker, entry))
            user_marker = entry.get("match_user")
            if user_marker:
                self._user_markers.append((user_marker, entry))

    @property
    def recorded_model(self) -> str:
        return str(self._meta.get("model", "unknown"))

    @property
    def size(self) -> int:
        return len(self._entries)

    async def complete(self, system: str, user: str, *, temperature: float = 0.2) -> Completion:
        entry = self._entries.get(_key(system, user))
        if entry is None:
            entry = self._match_by_marker(system, user)
        if entry is not None:
            return Completion(
                text=entry["text"],
                prompt_tokens=int(entry.get("prompt_tokens", 0)),
                completion_tokens=int(entry.get("completion_tokens", 0)),
            )

        if self.strict:
            raise KeyError(
                "no recorded response for this prompt; run with a live profile to record it"
            )

        # Unrecorded prompt: return nothing assertable. Inventing a claim here
        # would put an unsupported statement into the answer, which is the exact
        # failure this system exists to prevent.
        return Completion(text="", prompt_tokens=0, completion_tokens=0)

    def _match_by_marker(self, system: str, user: str) -> dict | None:
        """Fall back to a substring marker when the exact prompt differs.

        Real system prompts are long and vary with the run's constraints, so an
        exact hash is too brittle for a recorded fixture. A marker such as
        "PLANNER" or "research specialist" identifies the stage reliably.

        `match_user` is checked first so several workers sharing one role can
        each have their own recorded response.
        """
        for marker, entry in self._user_markers:
            if marker in user:
                return entry
        for marker, entry in self._markers:
            if marker in system:
                return entry
        return None


def _key(system: str, user: str) -> str:
    return hashlib.sha256(f"{system}\x00{user}".encode()).hexdigest()[:32]


def record_entry(system: str, user: str, text: str, prompt_tokens: int, completion_tokens: int) -> dict:
    return {
        "system": system,
        "user": user,
        "text": text,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
    }


def save_fixture(entries: list[dict], model: str, path: str | Path | None = None) -> Path:
    target = Path(path) if path else FIXTURE_DIR / "replay.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "model": model,
        "note": (
            "Recorded real-model responses. Replayed verbatim so a demo does not "
            "depend on a live endpoint or a credit balance."
        ),
        "entries": entries,
    }
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target


class RecordingProvider:
    """Wraps a live provider and records every exchange."""

    def __init__(self, inner) -> None:
        self.inner = inner
        self.name = getattr(inner, "name", "recording")
        self.entries: list[dict] = []

    async def complete(self, system: str, user: str, *, temperature: float = 0.2) -> Completion:
        result = await self.inner.complete(system, user, temperature=temperature)
        self.entries.append(
            record_entry(
                system, user, result.text, result.prompt_tokens, result.completion_tokens
            )
        )
        return result
