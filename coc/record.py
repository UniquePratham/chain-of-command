"""Record a real run into a replay fixture.

Usage:
    python -m coc.record "your prompt" --profile small

This runs the full team against a live model and saves every exchange, so the
demo can be replayed later without a key or a credit balance.
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from .dotenv import load_dotenv
from .models import new_id
from .profiles import provider_for
from .replay import RecordingProvider, save_fixture
from .runtime import RunLimits, TeamRuntime
from .tools import ToolBox


async def record(prompt: str, profile_name: str, out: str | None) -> int:
    profile, provider = provider_for(profile_name)
    recorder = RecordingProvider(provider)

    runtime = TeamRuntime(
        recorder,
        limits=RunLimits(max_workers=3, max_review_rounds=2, wall_clock_seconds=900),
        model_profile=profile.name,
        toolbox=ToolBox(max_calls=8),
    )
    result = await runtime.run(prompt, new_id("run"))

    print(f"status      : {result.status.value}")
    print(f"error       : {result.error}")
    print(f"model calls : {result.metrics.model_calls}")
    print(f"recorded    : {len(recorder.entries)} exchanges")
    print(f"claims      : {result.metrics.claims_accepted}/{result.metrics.claims_total}")

    if not recorder.entries:
        print("nothing recorded; not writing a fixture", file=sys.stderr)
        return 1

    path = save_fixture(recorder.entries, profile.model, out)
    print(f"wrote       : {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    load_dotenv(".env")
    parser = argparse.ArgumentParser(prog="coc.record")
    parser.add_argument("prompt")
    parser.add_argument("--profile", default="small")
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    return asyncio.run(record(args.prompt, args.profile, args.out))


if __name__ == "__main__":
    sys.exit(main())
