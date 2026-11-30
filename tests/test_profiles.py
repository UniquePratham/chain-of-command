"""Tests for model profiles and the .env loader."""

from __future__ import annotations

import json

import pytest

from coc.dotenv import load_dotenv
from coc.profiles import (
    MOCK_PROFILE,
    ProfileError,
    build_provider,
    get_profile,
    load_profiles,
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for var in ("COC_PROFILES", "COC_PROFILE", "TEST_KEY_A", "TEST_KEY_B"):
        monkeypatch.delenv(var, raising=False)


def test_mock_profile_always_available():
    profiles = load_profiles()
    assert "mock" in profiles
    assert profiles["mock"] == MOCK_PROFILE


def test_profiles_parse_from_env(monkeypatch):
    monkeypatch.setenv(
        "COC_PROFILES",
        json.dumps(
            {
                "small": {
                    "provider": "openai-compatible",
                    "base_url": "https://example.test/v1",
                    "model": "tiny",
                    "api_key_env": "TEST_KEY_A",
                }
            }
        ),
    )
    profiles = load_profiles()
    assert "small" in profiles
    assert profiles["small"].model == "tiny"


def test_invalid_profiles_json_is_rejected(monkeypatch):
    monkeypatch.setenv("COC_PROFILES", "{not json")
    with pytest.raises(ProfileError, match="not valid JSON"):
        load_profiles()


def test_unknown_profile_name_is_rejected():
    with pytest.raises(ProfileError, match="unknown model profile"):
        get_profile("does-not-exist")


def test_describe_never_includes_the_key(monkeypatch):
    monkeypatch.setenv("TEST_KEY_A", "sk-secret-value-123456")
    monkeypatch.setenv(
        "COC_PROFILES",
        json.dumps(
            {
                "p": {
                    "provider": "openai-compatible",
                    "base_url": "https://example.test/v1",
                    "model": "m",
                    "api_key_env": "TEST_KEY_A",
                }
            }
        ),
    )
    described = get_profile("p").describe()
    assert described["key_configured"] is True
    assert "sk-secret" not in json.dumps(described)


def test_missing_key_is_reported_by_name_not_value(monkeypatch):
    monkeypatch.setenv(
        "COC_PROFILES",
        json.dumps(
            {
                "p": {
                    "provider": "openai-compatible",
                    "base_url": "https://example.test/v1",
                    "model": "m",
                    "api_key_env": "TEST_KEY_B",
                }
            }
        ),
    )
    with pytest.raises(ProfileError, match="TEST_KEY_B"):
        build_provider(get_profile("p"))


def test_mock_profile_builds_mock_provider():
    provider = build_provider(MOCK_PROFILE)
    assert provider.name == "mock"


# ---------------------------------------------------------------- dotenv
def test_dotenv_reads_simple_pairs(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("FOO=bar\nBAZ=qux\n", encoding="utf-8")
    monkeypatch.delenv("FOO", raising=False)
    monkeypatch.delenv("BAZ", raising=False)
    applied = load_dotenv(env)
    assert applied == {"FOO": "bar", "BAZ": "qux"}


def test_dotenv_reads_multiline_single_quoted_json(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text(
        "COC_PROFILES='{\n  \"a\": {\"model\": \"m\"}\n}'\nOTHER=1\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("COC_PROFILES", raising=False)
    monkeypatch.delenv("OTHER", raising=False)
    load_dotenv(env)
    import os

    parsed = json.loads(os.environ["COC_PROFILES"])
    assert parsed["a"]["model"] == "m"
    assert os.environ["OTHER"] == "1"


def test_dotenv_does_not_override_existing_by_default(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("KEEP=from_file\n", encoding="utf-8")
    monkeypatch.setenv("KEEP", "from_env")
    load_dotenv(env)
    import os

    assert os.environ["KEEP"] == "from_env"


def test_dotenv_missing_file_is_harmless(tmp_path):
    assert load_dotenv(tmp_path / "nope.env") == {}
