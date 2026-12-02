"""Validate the submission against the SEED Hackathon 2026 rules.

Run this before you send anything:

    python scripts/validate_submission.py
    python scripts/validate_submission.py https://your-app.example.com/mcp

With no URL it checks the local build. With a URL it also connects to the
public endpoint the way a judge will and runs a full task through it.

Every check prints PASS or FAIL with the evidence that decided it.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f"  -- {detail}" if detail else ""))


def section(title: str) -> None:
    print(f"\n{title}")
    print("-" * len(title))


# ---------------------------------------------------------------- rule 1
def check_no_auth() -> None:
    section("Rule 1: no login, no password, no API key, no token")
    server_src = (ROOT / "coc" / "server.py").read_text(encoding="utf-8")
    http_src = (ROOT / "coc" / "http_app.py").read_text(encoding="utf-8")

    check(
        "no auth middleware in the server",
        not re.search(r"(Bearer|Authorization|api_key|token_verifier|auth_server)", server_src),
    )
    check(
        "no auth middleware in the HTTP app",
        not re.search(r"(Bearer|Authorization|api_key|token_verifier|auth_server)", http_src),
    )
    check(
        "default profile needs no key",
        "keyless" in os.environ.get("COC_PROFILE", "keyless"),
        f"COC_PROFILE={os.environ.get('COC_PROFILE', 'keyless')}",
    )


# ---------------------------------------------------------------- rule 2
def check_public_hosting_config() -> None:
    section("Rule 2: public https endpoint, not localhost or a tunnel")
    for name in ("Dockerfile", "render.yaml", "fly.toml", "Procfile", "vercel.json"):
        check(f"{name} present", (ROOT / name).is_file())

    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    check("Dockerfile binds 0.0.0.0", "0.0.0.0" in dockerfile)
    check("Dockerfile honours $PORT", "PORT" in dockerfile)
    check(
        "Dockerfile ships profiles",
        "COC_PROFILES_FILE" in dockerfile or "COC_PROFILES" in dockerfile,
    )

    render = (ROOT / "render.yaml").read_text(encoding="utf-8")
    check("render.yaml has a health check", "healthCheckPath" in render)


# ---------------------------------------------------------------- rule 3
def check_no_permission_errors() -> None:
    section("Rule 3: no permission errors, every tool works for anyone")
    from coc.server import build_server
    from coc.store import RunStore

    server = build_server(RunStore(":memory:"))
    tools = asyncio.run(server.list_tools())
    names = {t.name for t in tools}
    check("tools are registered", len(names) >= 10, f"{len(names)} tools")

    required = {
        "run_task", "get_task_status", "get_task_result",
        "get_task_trace", "run_single_agent",
    }
    missing = required - names
    check("brief's five tools exist", not missing, f"missing: {missing}" if missing else "")

    # Every tool must declare a description, or the model cannot choose it.
    undescribed = [t.name for t in tools if not (t.description or "").strip()]
    check("every tool has a description", not undescribed, str(undescribed))


# ---------------------------------------------------------------- rule 4
def check_streamable_http() -> None:
    section("Rule 4: Streamable HTTP transport at /mcp")
    from coc.http_app import app

    paths = [getattr(r, "path", None) for r in app.routes]
    check("/mcp route exists", "/mcp" in paths, str(paths))
    check("/healthz route exists", "/healthz" in paths)


# ---------------------------------------------------------------- rule 5
def check_tools_work() -> None:
    section("Rule 5: every tool returns a clear result or a clear error")
    from coc.server import build_server
    from coc.store import RunStore

    async def run() -> None:
        server = build_server(RunStore(":memory:"))

        async def call(name: str, **kwargs):
            result = await server.call_tool(name, kwargs)
            text = ""
            for block in result.content:
                if getattr(block, "text", None) is not None:
                    text = block.text
                    break
            return text

        health = json.loads(await call("health"))
        check("health returns ok", health.get("ok") is True)

        profiles = json.loads(await call("list_model_profiles"))
        blob = json.dumps(profiles)
        check("profiles never expose a key", "sk-" not in blob and "api_key" not in blob.lower())

        started = json.loads(
            await call("run_task", prompt="What is a bloom filter?", profile="keyless")
        )
        task_id = started["task_id"]
        check("run_task returns a task id immediately", bool(task_id), task_id)

        state = {}
        for _ in range(400):
            state = json.loads(await call("get_task_status", task_id=task_id))
            if state["status"] in ("completed", "failed"):
                break
            await asyncio.sleep(0.25)
        check("task completes", state.get("status") == "completed", str(state.get("status")))

        result = json.loads(await call("get_task_result", task_id=task_id))
        check("result has an answer", bool(result.get("answer")), f"{len(result.get('answer',''))} chars")
        check("result has claims", bool(result.get("claims")), f"{len(result.get('claims',[]))} claims")

        trace = json.loads(await call("get_task_trace", task_id=task_id))
        check("trace names the agents", bool(trace.get("agents")), f"{len(trace.get('agents',[]))} agents")

        baseline = json.loads(
            await call("run_single_agent", prompt="What is a bloom filter?", profile="keyless")
        )
        check("single agent returns an answer", bool(baseline.get("answer")))

        # A bad id must produce a clear error, not a crash.
        try:
            await call("get_task_result", task_id="does-not-exist")
            check("unknown id raises a clear error", False, "returned success")
        except Exception:
            check("unknown id raises a clear error", True)

        reset = json.loads(await call("reset_demo_data"))
        check("reset_demo_data works", reset.get("ok") is True, f"removed {reset.get('removed')}")

    asyncio.run(run())


# ---------------------------------------------------------------- rule 6
def check_quick_answers() -> None:
    section("Rule 6: quick answers, long jobs return an id first")
    server_src = (ROOT / "coc" / "server.py").read_text(encoding="utf-8")
    check(
        "run_task returns before the work finishes",
        "asyncio.create_task" in server_src,
    )
    check(
        "a status tool exists for polling",
        "get_task_status" in server_src,
    )


# ---------------------------------------------------------------- evidence
def check_evidence_integrity() -> None:
    section("Evidence integrity: the project's own claim")
    from coc.models import Claim, ClaimStatus, ClaimType, Evidence, EvidenceKind
    from coc.registry import ClaimRegistry, EvidenceRegistry

    ev = EvidenceRegistry()
    claims = ClaimRegistry(ev)

    unsupported = claims.add(
        Claim(text="Throughput was 5000.", claim_type=ClaimType.SOURCED_FACT)
    )
    check("a claim with no evidence is rejected", bool(claims.validate(unsupported)))

    try:
        Evidence(kind=EvidenceKind.RETRIEVED_PASSAGE, source_ref="https://x", excerpt="")
        check("a URL alone is not evidence", False, "constructed with no excerpt")
    except Exception:
        check("a URL alone is not evidence", True)

    from coc.runtime import _strip_invalid_citations

    cleaned = _strip_invalid_citations("Fact [1]. Invented [9].", 1)
    check("invented citations are stripped", "[9]" not in cleaned, cleaned)


# ---------------------------------------------------------------- tests
def check_test_suite() -> None:
    section("Test suite")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    tail = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
    check("all tests pass", proc.returncode == 0, tail)


# ---------------------------------------------------------------- repo
def check_repo() -> None:
    section("Rule 3 (submission): repository is shareable")
    git_dir = ROOT / ".git"
    check("git repository exists", git_dir.is_dir())

    if git_dir.is_dir():
        log = subprocess.run(
            ["git", "log", "--oneline"], cwd=ROOT, capture_output=True, text=True
        )
        commits = [c for c in (log.stdout or "").splitlines() if c.strip()]
        check("commit history exists", len(commits) >= 5, f"{len(commits)} commits")

        tracked = subprocess.run(
            ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True
        ).stdout
        tracked_files = [line.strip() for line in tracked.splitlines() if line.strip()]
        check(".env is not tracked", ".env" not in tracked_files)
        check(".env.example is tracked", ".env.example" in tracked_files)
        check("no database files tracked", "coc_runs.db" not in tracked_files)

        # A secret must never be committed.
        leak = re.search(r"sk-or-v1-[A-Za-z0-9]{20,}", tracked)
        check("no API key in tracked files", leak is None)


# ---------------------------------------------------------------- live
async def check_live_endpoint(url: str) -> None:
    section(f"Live endpoint: {url}")
    try:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client
    except ImportError:
        check("MCP client available", False, "mcp package missing")
        return

    try:
        async with streamable_http_client(url) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                check("endpoint accepts a connection with no credentials", True)

                tools = await session.list_tools()
                names = {t.name for t in tools.tools}
                check("tools are listed", len(names) >= 10, f"{len(names)} tools")

                required = {
                    "run_task", "get_task_status", "get_task_result",
                    "get_task_trace", "run_single_agent",
                }
                check("brief's five tools are reachable", required <= names)

                started = await session.call_tool(
                    "run_task", {"prompt": "What is a bloom filter?"}
                )
                payload = json.loads(started.content[0].text)
                task_id = payload["task_id"]
                check("run_task works over the public endpoint", bool(task_id), task_id)

                state = {}
                for _ in range(400):
                    st = await session.call_tool("get_task_status", {"task_id": task_id})
                    state = json.loads(st.content[0].text)
                    if state["status"] in ("completed", "failed"):
                        break
                    await asyncio.sleep(0.5)
                check("task completes over the public endpoint", state.get("status") == "completed")

                result = await session.call_tool("get_task_result", {"task_id": task_id})
                body = json.loads(result.content[0].text)
                check("answer is returned", bool(body.get("answer")))

                trace = await session.call_tool("get_task_trace", {"task_id": task_id})
                tr = json.loads(trace.content[0].text)
                check("trace is returned", bool(tr.get("agents")))

                base = await session.call_tool(
                    "run_single_agent", {"prompt": "What is a bloom filter?"}
                )
                b = json.loads(base.content[0].text)
                check("single agent works over the public endpoint", bool(b.get("answer")))
    except Exception as exc:  # noqa: BLE001 - reported, not swallowed
        check("endpoint reachable", False, _describe(exc))


def _describe(exc: BaseException) -> str:
    """Flatten an ExceptionGroup so the real cause is visible.

    The MCP client runs inside a TaskGroup, so any failure arrives wrapped and
    the outer message says nothing useful.
    """
    parts: list[str] = []
    stack: list[BaseException] = [exc]
    while stack:
        current = stack.pop(0)
        parts.append(f"{type(current).__name__}: {str(current)[:160]}")
        stack.extend(getattr(current, "exceptions", []) or [])
        if current.__cause__ is not None:
            stack.append(current.__cause__)
    return " <- ".join(parts[:4])


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    url = args[0] if args else ""
    if url and not url.rstrip("/").endswith("/mcp"):
        url = url.rstrip("/") + "/mcp"

    print("SEED Hackathon 2026 -- submission validation")
    print(f"project: {ROOT}")

    check_no_auth()
    check_public_hosting_config()
    check_no_permission_errors()
    check_streamable_http()
    check_tools_work()
    check_quick_answers()
    check_evidence_integrity()
    check_test_suite()
    check_repo()

    if url:
        asyncio.run(check_live_endpoint(url))
    else:
        section("Live endpoint")
        print("  skipped -- pass your public URL to test it:")
        print("    python scripts/validate_submission.py https://your-app.example.com/mcp")

    failed = [n for n, ok, _ in results if not ok]
    print()
    print("=" * 60)
    print(f"{len(results) - len(failed)}/{len(results)} checks passed")
    if failed:
        print("\nFAILED:")
        for name in failed:
            print(f"  - {name}")
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
