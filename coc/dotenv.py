"""Minimal .env loader.

Handles the one shape this project needs: single-line `KEY=value` pairs and
multi-line single-quoted values (used for the COC_PROFILES JSON blob).

It never prints, logs, or returns a value to a caller that did not ask for it by
name, and it never overwrites a variable already set in the real environment.
"""

from __future__ import annotations

import os
from pathlib import Path


def load_dotenv(path: str | Path = ".env", *, override: bool = False) -> dict[str, str]:
    """Read a .env file into os.environ. Returns the names that were set."""
    file = Path(path)
    if not file.is_file():
        return {}

    text = file.read_text(encoding="utf-8")
    pairs = _parse(text)

    applied: dict[str, str] = {}
    for key, value in pairs.items():
        if not override and key in os.environ:
            continue
        os.environ[key] = value
        applied[key] = value
    return applied


def _parse(text: str) -> dict[str, str]:
    pairs: dict[str, str] = {}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        i += 1

        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in line:
            continue

        key, _, rest = line.partition("=")
        key = key.strip()
        rest = rest.strip()

        # Multi-line single-quoted value: keep reading until the closing quote.
        if rest.startswith("'") and not _closed(rest, "'"):
            buffer = [rest[1:]]
            while i < len(lines):
                nxt = lines[i]
                i += 1
                if _closed(nxt, "'"):
                    buffer.append(nxt[: nxt.rfind("'")])
                    break
                buffer.append(nxt)
            value = "\n".join(buffer)
        elif rest.startswith('"') and not _closed(rest, '"'):
            buffer = [rest[1:]]
            while i < len(lines):
                nxt = lines[i]
                i += 1
                if _closed(nxt, '"'):
                    buffer.append(nxt[: nxt.rfind('"')])
                    break
                buffer.append(nxt)
            value = "\n".join(buffer)
        else:
            value = _unquote(rest)

        pairs[key] = value
    return pairs


def _closed(text: str, quote: str) -> bool:
    """True when the quote character appears again after position 0."""
    return text.rfind(quote) > 0


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value
