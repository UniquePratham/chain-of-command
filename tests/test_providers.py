"""Tests for provider configuration and secret handling."""

from __future__ import annotations

import pytest

from coc.providers import MockProvider, get_provider, redact


def test_default_provider_is_mock(monkeypatch):
    monkeypatch.delenv("COC_PROVIDER", raising=False)
    assert isinstance(get_provider(), MockProvider)


def test_mock_provider_is_deterministic():
    import asyncio

    a = asyncio.run(MockProvider().complete("sys", "user"))
    b = asyncio.run(MockProvider().complete("sys", "user"))
    assert a.text == b.text


def test_openai_provider_requires_configuration(monkeypatch):
    monkeypatch.setenv("COC_PROVIDER", "openai-compatible")
    for var in ("COC_BASE_URL", "COC_API_KEY", "COC_MODEL"):
        monkeypatch.delenv(var, raising=False)
    with pytest.raises(RuntimeError, match="requires"):
        get_provider()


def test_openai_provider_never_reprs_the_key(monkeypatch):
    monkeypatch.setenv("COC_PROVIDER", "openai-compatible")
    monkeypatch.setenv("COC_BASE_URL", "https://api.example.com/v1")
    monkeypatch.setenv("COC_API_KEY", "sk-supersecretvalue123456")
    monkeypatch.setenv("COC_MODEL", "some-model")
    provider = get_provider()
    assert "supersecret" not in repr(provider)


def test_unknown_profile_is_rejected(monkeypatch):
    monkeypatch.setenv("COC_PROVIDER", "not-a-provider")
    with pytest.raises(ValueError, match="unknown provider"):
        get_provider()


@pytest.mark.parametrize(
    "text,secret",
    [
        ("key is sk-abcdefghijklmnop", "sk-abcdefghijklmnop"),
        ("api_key=topsecretvalue", "topsecretvalue"),
        ("Authorization: Bearer abc123def456", "abc123def456"),
    ],
)
def test_redact_removes_credentials(text, secret):
    assert secret not in redact(text)
