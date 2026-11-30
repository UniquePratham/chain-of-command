"""Tests for the replay provider."""

from __future__ import annotations

import json

import pytest

from coc.replay import RecordingProvider, ReplayProvider, save_fixture
from coc.providers import Completion


def test_replay_returns_recorded_text(tmp_path):
    fixture = tmp_path / "r.json"
    save_fixture(
        [{"system": "S", "user": "U", "text": "recorded answer", "prompt_tokens": 5,
          "completion_tokens": 3}],
        model="test-model",
        path=fixture,
    )
    provider = ReplayProvider(fixture)
    result = __import__("asyncio").run(provider.complete("S", "U"))
    assert result.text == "recorded answer"
    assert result.prompt_tokens == 5
    assert provider.recorded_model == "test-model"


def test_replay_returns_empty_for_unrecorded_prompts(tmp_path):
    """An unrecorded prompt must not produce an assertable claim."""
    fixture = tmp_path / "r.json"
    save_fixture([], model="m", path=fixture)
    provider = ReplayProvider(fixture)
    result = __import__("asyncio").run(provider.complete("unknown", "prompt"))
    assert result.text == ""


def test_replay_strict_mode_raises(tmp_path):
    fixture = tmp_path / "r.json"
    save_fixture([], model="m", path=fixture)
    provider = ReplayProvider(fixture, strict=True)
    with pytest.raises(KeyError):
        __import__("asyncio").run(provider.complete("unknown", "prompt"))


def test_missing_fixture_is_harmless(tmp_path):
    provider = ReplayProvider(tmp_path / "nope.json")
    assert provider.size == 0


@pytest.mark.asyncio
async def test_recording_provider_captures_exchanges():
    class Inner:
        name = "inner"

        async def complete(self, system, user, *, temperature=0.2):
            return Completion(text="hi", prompt_tokens=1, completion_tokens=2)

    recorder = RecordingProvider(Inner())
    await recorder.complete("sys", "usr")
    assert len(recorder.entries) == 1
    assert recorder.entries[0]["text"] == "hi"
    assert recorder.entries[0]["system"] == "sys"


def test_shipped_fixture_is_valid():
    from coc.replay import FIXTURE_DIR

    path = FIXTURE_DIR / "replay.json"
    assert path.is_file(), "the shipped replay fixture is missing"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["entries"], "the shipped fixture has no entries"
    assert data["model"]
