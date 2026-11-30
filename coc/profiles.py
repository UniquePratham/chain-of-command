"""Model profile registry.

A profile is a named bundle of provider settings resolved **server-side** from
the environment. The MCP caller passes a profile *name*, never a key, so a
judge can run the team on their own model without a secret crossing a tool
argument, a log line, or a response body.

Profiles are declared in COC_PROFILES as a JSON object:

    COC_PROFILES='{
      "small":  {"provider":"openai-compatible","base_url":"...","model":"...","api_key_env":"GROQ_API_KEY"},
      "strong": {"provider":"openai-compatible","base_url":"...","model":"...","api_key_env":"OPENAI_API_KEY"}
    }'

`api_key_env` names the environment variable holding the key. The key itself is
never stored in the profile.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from .providers import MockProvider, OpenAICompatibleProvider, Provider


class ProfileError(RuntimeError):
    pass


@dataclass(frozen=True)
class ModelProfile:
    name: str
    provider: str
    model: str = ""
    base_url: str = ""
    api_key_env: str = ""
    temperature: float = 0.2
    max_tokens: int = 0
    extra: dict = field(default_factory=dict)

    def describe(self) -> dict:
        """Public description. Never includes the key or its value."""
        return {
            "name": self.name,
            "provider": self.provider,
            "model": self.model,
            "base_url": self.base_url,
            "key_configured": bool(self.api_key_env and os.environ.get(self.api_key_env)),
        }


MOCK_PROFILE = ModelProfile(name="mock", provider="mock", model="deterministic-mock")


def _parse_profiles(raw: str) -> dict[str, ModelProfile]:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ProfileError(f"COC_PROFILES is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ProfileError("COC_PROFILES must be a JSON object of name -> profile")

    profiles: dict[str, ModelProfile] = {}
    for name, spec in data.items():
        if not isinstance(spec, dict):
            raise ProfileError(f"profile {name!r} must be an object")
        profiles[name] = ModelProfile(
            name=name,
            provider=str(spec.get("provider", "openai-compatible")),
            model=str(spec.get("model", "")),
            base_url=str(spec.get("base_url", "")),
            api_key_env=str(spec.get("api_key_env", "")),
            temperature=float(spec.get("temperature", 0.2)),
            max_tokens=int(spec.get("max_tokens", 0)),
            extra={k: v for k, v in spec.items() if k not in {
                "provider", "model", "base_url", "api_key_env", "temperature", "max_tokens"
            }},
        )
    return profiles


def load_profiles() -> dict[str, ModelProfile]:
    """All configured profiles, always including the keyless and mock defaults.

    Profiles come from COC_PROFILES (inline JSON) or COC_PROFILES_FILE (a path).
    The file form exists because Docker's ENV parsing strips the quotes out of
    an inline JSON value, which silently breaks every profile.
    """
    profiles: dict[str, ModelProfile] = {
        "mock": MOCK_PROFILE,
        "keyless": ModelProfile(
            name="keyless",
            provider="keyless",
            model="tool-grounded (no model key required)",
        ),
    }

    raw = os.environ.get("COC_PROFILES", "").strip()
    if not raw:
        path = os.environ.get("COC_PROFILES_FILE", "").strip()
        if path and os.path.isfile(path):
            raw = open(path, encoding="utf-8").read()

    if raw:
        profiles.update(_parse_profiles(raw))
    return profiles


def get_profile(name: str | None = None) -> ModelProfile:
    profiles = load_profiles()
    key = (name or os.environ.get("COC_PROFILE") or "mock").strip()
    if key not in profiles:
        raise ProfileError(
            f"unknown model profile {key!r}. Available: {', '.join(sorted(profiles))}"
        )
    return profiles[key]


def build_provider(profile: ModelProfile) -> Provider:
    """Instantiate the provider for a profile, reading the key from its env var."""
    if profile.provider in ("mock", "offline", "test"):
        return MockProvider()

    if profile.provider in ("replay", "recorded"):
        from .replay import ReplayProvider

        return ReplayProvider(profile.extra.get("fixture") or None)

    if profile.provider in ("keyless", "tools-only"):
        from .keyless import KeylessProvider
        from .tools import ToolBox

        return KeylessProvider(ToolBox(max_calls=int(profile.extra.get("max_calls", 10))))

    if profile.provider in ("openai-compatible", "openai", "compatible"):
        missing = [
            field_name
            for field_name, value in (
                ("base_url", profile.base_url),
                ("model", profile.model),
                ("api_key_env", profile.api_key_env),
            )
            if not value
        ]
        if missing:
            raise ProfileError(
                f"profile {profile.name!r} is missing: {', '.join(missing)}"
            )
        api_key = os.environ.get(profile.api_key_env, "")
        if not api_key:
            raise ProfileError(
                f"profile {profile.name!r} expects its key in ${profile.api_key_env}, "
                "which is not set"
            )
        return OpenAICompatibleProvider(
            base_url=profile.base_url,
            api_key=api_key,
            model=profile.model,
            timeout=float(profile.extra.get("timeout", 90.0)),
            max_tokens=int(profile.max_tokens or 1024),
        )

    raise ProfileError(f"profile {profile.name!r} has unknown provider {profile.provider!r}")


def provider_for(name: str | None = None) -> tuple[ModelProfile, Provider]:
    profile = get_profile(name)
    return profile, build_provider(profile)
