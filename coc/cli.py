"""Command line entry point.

    python -m coc.cli run "your prompt"              # run the team
    python -m coc.cli compare "your prompt"          # team vs single agent
    python -m coc.cli bench                          # cross-domain benchmark
    python -m coc.cli grade <run_id>                 # blind A/B grading sheet
    python -m coc.cli profiles                       # list model profiles
    python -m coc.cli serve                          # start the MCP server
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from .baseline import compare, run_baseline
from .dotenv import load_dotenv
from .models import RunStatus, new_id
from .profiles import ProfileError, load_profiles, provider_for
from .runtime import RunLimits, TeamRuntime
from .store import RunStore
from .tools import ToolBox

BENCH_PROMPTS = [
    ("technical explanation", "Explain how a write-ahead log keeps a database consistent after a crash."),
    ("evidence-backed comparison", "Compare two approaches to rate limiting an HTTP API and recommend one."),
    ("structured planning", "Plan a four-week migration from a monolith to two services."),
    ("quantitative analysis", "Estimate the monthly cost of serving 10 million requests with a 95 percent cache hit rate."),
    ("document synthesis", "Summarise the tradeoffs between optimistic and pessimistic locking for a booking system."),
]


def _print_run(result) -> None:
    print(f"run_id      : {result.run_id}")
    print(f"status      : {result.status.value}")
    print(f"profile     : {result.model_profile}")
    if result.error:
        print(f"error       : {result.error}")
    m = result.metrics
    print(f"agents      : {m.agents_created}")
    print(f"messages    : {m.messages_sent}")
    print(f"model calls : {m.model_calls}")
    print(f"tool calls  : {m.tool_calls}  (evidence from tools: {m.evidence_from_tools})")
    if m.injection_attempts:
        print(f"injection   : {m.injection_attempts} source(s) tried to instruct the agent")
    print(f"tokens      : {m.total_tokens}")
    print(f"wall clock  : {m.wall_clock_seconds:.2f}s")
    print(f"claims      : {m.claims_total} total, {m.claims_accepted} accepted, "
          f"{m.claims_unresolved} unresolved")
    print(f"reviews     : {m.review_rounds} round(s)")
    print()
    print("ANSWER")
    print("-" * 60)
    print(result.answer or "(no answer asserted)")


def _build_runtime(profile_name: str, rounds: int, workers: int, tools: bool) -> TeamRuntime:
    profile, provider = provider_for(profile_name)
    return TeamRuntime(
        provider,
        limits=RunLimits(max_review_rounds=rounds, max_workers=workers),
        model_profile=profile.name,
        toolbox=ToolBox() if tools else None,
    )


async def cmd_run(prompt: str, profile: str, rounds: int, workers: int, tools: bool) -> int:
    runtime = _build_runtime(profile, rounds, workers, tools)
    run_id = new_id("run")
    result = await runtime.run(prompt, run_id)
    RunStore(os.environ.get("COC_DB", "coc_runs.db")).save(result)
    _print_run(result)
    return 0 if result.status is RunStatus.COMPLETED else 1


async def cmd_compare(prompt: str, profile: str, rounds: int, tools: bool) -> int:
    profile_obj, provider = provider_for(profile)
    runtime = TeamRuntime(
        provider,
        limits=RunLimits(max_review_rounds=rounds),
        model_profile=profile_obj.name,
        toolbox=ToolBox() if tools else None,
    )
    run_id = new_id("run")
    team = await runtime.run(prompt, run_id)
    baseline = await run_baseline(provider, prompt, run_id, model_profile=profile_obj.name)
    store = RunStore(os.environ.get("COC_DB", "coc_runs.db"))
    store.save(team)
    store.save_baseline(run_id, baseline)
    print(json.dumps(compare(team, baseline), indent=2))
    return 0


async def cmd_bench(out_path: Path, profile: str, tools: bool) -> int:
    profile_obj, provider = provider_for(profile)
    rows = []
    for domain, prompt in BENCH_PROMPTS:
        run_id = new_id("run")
        runtime = TeamRuntime(
            provider,
            model_profile=profile_obj.name,
            toolbox=ToolBox() if tools else None,
        )
        team = await runtime.run(prompt, run_id)
        baseline = await run_baseline(provider, prompt, run_id, model_profile=profile_obj.name)
        row = compare(team, baseline)
        row["domain"] = domain
        rows.append(row)
        print(f"{domain:28} team={team.status.value:10} "
              f"claims={team.metrics.claims_accepted}/{team.metrics.claims_total} "
              f"calls={team.metrics.model_calls} tools={team.metrics.tool_calls}")

    payload = {
        "model_profile": profile_obj.name,
        "model": profile_obj.model,
        "tools_enabled": tools,
        "note": (
            "Mock profile: these numbers exercise the orchestration and review "
            "machinery. They are not a quality comparison between models."
            if profile_obj.provider == "mock"
            else "Real model. Quality still needs blind rubric scoring."
        ),
        "runs": rows,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nwrote {out_path}")
    return 0


def cmd_profiles() -> int:
    profiles = load_profiles()
    print(f"{'name':12} {'provider':20} {'model':46} key")
    print("-" * 92)
    for name in sorted(profiles):
        p = profiles[name]
        d = p.describe()
        key_state = "yes" if d["key_configured"] else ("n/a" if p.provider == "mock" else "MISSING")
        if p.provider in ("replay", "keyless"):
            key_state = "n/a"
        print(f"{name:12} {p.provider:20} {p.model[:46]:46} {key_state}")
    return 0


def cmd_grade(run_id: str, db: str) -> int:
    from .grading import build_grading_sheet

    store = RunStore(db)
    team = store.get(run_id)
    if team is None:
        print(f"no such run: {run_id}", file=sys.stderr)
        return 1
    baseline = store.get_baseline(run_id)
    if baseline is None:
        print(
            f"run {run_id} has no stored baseline; rerun with `compare` first",
            file=sys.stderr,
        )
        return 1
    print(json.dumps(build_grading_sheet(team, baseline), indent=2))
    return 0


def cmd_dashboard(db: str, out: str) -> int:
    from .dashboard import write_dashboard

    store = RunStore(db)
    runs = store.list_runs()
    if not runs:
        print(f"no runs in {db}", file=sys.stderr)
        return 1
    index = write_dashboard(store, out)
    print(f"wrote {index} ({len(runs)} run page(s))")
    return 0


def cmd_serve(transport: str) -> int:
    from .server import build_server

    build_server().run(transport=transport)
    return 0


def main(argv: list[str] | None = None) -> int:
    load_dotenv(".env")

    parser = argparse.ArgumentParser(prog="coc", description="Chain of Command")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="run the agent team on a prompt")
    p_run.add_argument("prompt")
    p_run.add_argument("--profile", default=None, help="model profile name")
    p_run.add_argument("--rounds", type=int, default=2)
    p_run.add_argument("--workers", type=int, default=4)
    p_run.add_argument("--no-tools", action="store_true", help="disable the tool layer")

    p_cmp = sub.add_parser("compare", help="team vs single-agent baseline")
    p_cmp.add_argument("prompt")
    p_cmp.add_argument("--profile", default=None)
    p_cmp.add_argument("--rounds", type=int, default=2)
    p_cmp.add_argument("--no-tools", action="store_true")

    p_bench = sub.add_parser("bench", help="run the cross-domain benchmark")
    p_bench.add_argument("--out", default="artifacts/benchmark_results.json")
    p_bench.add_argument("--profile", default=None)
    p_bench.add_argument("--no-tools", action="store_true")

    p_grade = sub.add_parser("grade", help="emit a blind A/B grading sheet")
    p_grade.add_argument("run_id")
    p_grade.add_argument("--db", default="coc_runs.db")

    p_dash = sub.add_parser("dashboard", help="render the run store to HTML")
    p_dash.add_argument("--db", default="coc_runs.db")
    p_dash.add_argument("--out", default="artifacts/dashboard")

    sub.add_parser("profiles", help="list configured model profiles")

    p_serve = sub.add_parser("serve", help="start the MCP server")
    p_serve.add_argument("--transport", default="stdio", choices=["stdio", "sse", "streamable-http"])

    args = parser.parse_args(argv)

    try:
        if args.command == "run":
            return asyncio.run(
                cmd_run(args.prompt, args.profile, args.rounds, args.workers, not args.no_tools)
            )
        if args.command == "compare":
            return asyncio.run(
                cmd_compare(args.prompt, args.profile, args.rounds, not args.no_tools)
            )
        if args.command == "bench":
            return asyncio.run(cmd_bench(Path(args.out), args.profile, not args.no_tools))
        if args.command == "profiles":
            return cmd_profiles()
        if args.command == "grade":
            return cmd_grade(args.run_id, args.db)
        if args.command == "dashboard":
            return cmd_dashboard(args.db, args.out)
        if args.command == "serve":
            return cmd_serve(args.transport)
    except ProfileError as exc:
        print(f"profile error: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
