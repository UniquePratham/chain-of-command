"""Collect the real numbers the slides will quote.

Every figure here is measured from the running system, so the deck cannot drift
from the code.
"""

import asyncio
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from coc.keyless import KeylessProvider
from coc.models import ClaimStatus
from coc.runtime import RunLimits, TeamRuntime
from coc.server import build_server
from coc.store import RunStore
from coc.tools import ToolBox


async def main() -> dict:
    facts: dict = {}

    # Tool count
    server = build_server(RunStore(":memory:"))
    tools = await server.list_tools()
    tool_list = tools.tools if hasattr(tools, "tools") else tools
    facts["tool_count"] = len(tool_list)
    facts["tool_names"] = sorted(t.name for t in tool_list)

    # A real run
    rt = TeamRuntime(
        KeylessProvider(ToolBox(max_calls=10)),
        limits=RunLimits(max_workers=2, max_review_rounds=1, wall_clock_seconds=120),
        model_profile="keyless",
        toolbox=ToolBox(max_calls=10),
        max_tool_steps=0,
    )
    r = await rt.run("What is a bloom filter?", "facts")
    facts["run"] = {
        "status": r.status.value,
        "agents": r.metrics.agents_created,
        "claims_total": r.metrics.claims_total,
        "claims_accepted": r.metrics.claims_accepted,
        "claims_unresolved": r.metrics.claims_unresolved,
        "evidence": len(r.evidence),
        "model_calls": r.metrics.model_calls,
        "wall_clock": round(r.metrics.wall_clock_seconds, 2),
        "answer_chars": len(r.answer),
    }
    facts["sample_claim"] = r.claims[0].text[:200] if r.claims else ""
    facts["sample_source"] = r.evidence[0].source_ref if r.evidence else ""
    facts["sample_excerpt"] = r.evidence[0].excerpt[:200] if r.evidence else ""

    # Test count
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--collect-only"],
        cwd=ROOT, capture_output=True, text=True,
    )
    for line in (proc.stdout or "").splitlines():
        if "test" in line and "collected" in line:
            facts["test_count"] = int(line.split()[0])
            break

    # Source size
    facts["source_lines"] = sum(
        len(p.read_text(encoding="utf-8").splitlines())
        for p in (ROOT / "coc").glob("*.py")
    )
    facts["modules"] = len(list((ROOT / "coc").glob("*.py")))

    # Commits
    log = subprocess.run(
        ["git", "log", "--oneline"], cwd=ROOT, capture_output=True, text=True
    )
    facts["commits"] = len([c for c in (log.stdout or "").splitlines() if c.strip()])

    return facts


if __name__ == "__main__":
    facts = asyncio.run(main())
    out = ROOT / "artifacts" / "facts.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(facts, indent=2), encoding="utf-8")
    print(json.dumps(facts, indent=2))
