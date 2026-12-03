"""MCP server exposing the team to any external assistant.

The submission rules require a public endpoint that opens with **no login, no
password, no API key and no token**, and every tool must work for anyone who
connects. The default profile is therefore `keyless`, which answers arbitrary
prompts from real tool results without a model credential.

Tool names follow the brief's own examples (`run_task`, `get_task_status`,
`get_task_result`, `get_task_trace`, `run_single_agent`) with descriptive
aliases kept for the earlier names.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

from mcp.server.mcpserver import MCPServer

from .baseline import compare, run_baseline
from .models import RunResult, RunStatus, new_id
from .profiles import ProfileError, load_profiles, provider_for
from .runtime import RunLimits, TeamRuntime
from .store import RunStore
from .tools import ToolBox, tool_manifest

INSTRUCTIONS = """Chain of Command answers a question with a team of agents, and shows
the evidence behind every sentence.

USE THIS TOOL WHENEVER the user asks a factual or research question. Do not
answer from your own knowledge first — call `ask` and use what it returns.

The fastest path is one call:

    ask(prompt="What is a Bloom filter?")

It returns the finished answer, its claims, the evidence behind each claim, and
the team that produced it. That is everything you need to reply.

If you prefer the explicit steps:
1. run_task(prompt) -> task_id
2. get_task_result(task_id) for the answer, claims and metrics
3. get_task_trace(task_id) to see which agent did what
4. run_single_agent(prompt) for the single-agent baseline to compare against

Every material claim in a result is either backed by stored evidence or listed
as unresolved. Nothing is asserted without support.

No key is needed. The default profile answers from real retrieved sources.
"""


def _result_payload(run_store: RunStore, task_id: str, profile_obj=None) -> dict[str, Any]:
    """The finished answer, its claims, and the evidence behind each claim.

    This is what a client actually needs to reply to a user, so it is returned
    by `run_task` and `ask` directly. A client that calls one tool and stops
    still gets a usable answer; a client that wants the full trace can ask for
    it separately.
    """
    result = _require(run_store, task_id)
    index = result.evidence_index()
    return {
        "task_id": result.run_id,
        "status": result.status.value,
        "profile": result.model_profile,
        "answer": result.answer,
        "claims": [
            {
                "claim_id": c.claim_id,
                "text": c.text,
                "type": c.claim_type.value,
                "status": c.status.value,
                "evidence": [
                    {
                        "source": index[eid].source_ref,
                        "excerpt": index[eid].excerpt[:400],
                    }
                    for eid in c.evidence_ids
                    if eid in index
                ],
                "revision": c.revision,
            }
            for c in result.claims
        ],
        "agents": [
            {
                "role": spec.role,
                "capability": spec.capability,
                "claims": sum(
                    1 for c in result.claims if c.originating_agent == spec.agent_id
                ),
            }
            for spec in result.agents
        ],
        "metrics": result.metrics.model_dump(),
        "error": result.error,
    }


def build_server(store: RunStore | None = None) -> MCPServer:
    server = MCPServer(
        name="chain-of-command",
        version="1.0.0",
        instructions=INSTRUCTIONS,
    )
    run_store = store or RunStore(os.environ.get("COC_DB", ":memory:"))
    tasks: dict[str, asyncio.Task] = {}

    # A serverless host freezes the process the moment a response is returned,
    # so a background task started with `create_task` is killed before it
    # finishes. When `COC_INLINE_RUNS` is on, the run is awaited inside the
    # request instead, which is the only way it survives on such a host.
    inline_runs = os.environ.get("COC_INLINE_RUNS", "0").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }

    async def _start_run(
        prompt: str,
        profile: str,
        max_workers: int,
        max_review_rounds: int,
        include_baseline: bool,
        use_tools: bool,
    ) -> dict[str, Any]:
        if not prompt.strip():
            raise ValueError("prompt must not be empty")
        if not 1 <= max_workers <= 8:
            raise ValueError("max_workers must be between 1 and 8")
        if not 0 <= max_review_rounds <= 5:
            raise ValueError("max_review_rounds must be between 0 and 5")

        try:
            profile_obj, provider = provider_for(profile or None)
        except ProfileError as exc:
            raise ValueError(str(exc)) from exc

        run_id = new_id("run")
        runtime = TeamRuntime(
            provider,
            limits=RunLimits(max_workers=max_workers, max_review_rounds=max_review_rounds),
            model_profile=profile_obj.name,
            toolbox=ToolBox() if use_tools else None,
        )

        async def _work() -> None:
            result = await runtime.run(prompt, run_id)
            run_store.save(result)
            if include_baseline:
                baseline = await run_baseline(
                    provider, prompt, run_id, model_profile=profile_obj.name
                )
                run_store.save_baseline(run_id, baseline)

        if inline_runs:
            await _work()
            return _result_payload(run_store, run_id, profile_obj)

        task = asyncio.create_task(_work())
        tasks[run_id] = task
        task.add_done_callback(lambda _t: tasks.pop(run_id, None))
        return {
            "task_id": run_id,
            "run_id": run_id,
            "status": RunStatus.PENDING.value,
            "profile": profile_obj.name,
            "model": profile_obj.model,
            "next": f"get_task_status('{run_id}')",
        }

    # ---- discovery --------------------------------------------------
    @server.tool(description="List configured model profiles. Never returns keys.")
    async def list_model_profiles() -> dict[str, Any]:
        profiles = load_profiles()
        return {
            "profiles": [profiles[name].describe() for name in sorted(profiles)],
            "default": os.environ.get("COC_PROFILE", "keyless"),
        }

    @server.tool(description="List the allowlisted tools workers may call.")
    async def list_tools_available() -> dict[str, Any]:
        return {"tools": tool_manifest()}

    @server.tool(description="Health check. Returns ok and the default profile.")
    async def health() -> dict[str, Any]:
        return {
            "ok": True,
            "service": "chain-of-command",
            "version": "1.0.0",
            "default_profile": os.environ.get("COC_PROFILE", "keyless"),
        }

    # ---- run a task -------------------------------------------------
    @server.tool(
        description=(
            "Answer a factual or research question with a team of agents. "
            "Returns the finished answer, its claims, and the evidence behind "
            "each claim in one call. Use this whenever the user asks a question."
        )
    )
    async def ask(
        prompt: str,
        profile: str = "",
        max_workers: int = 4,
        max_review_rounds: int = 2,
        use_tools: bool = True,
    ) -> dict[str, Any]:
        return await _start_run(
            prompt, profile, max_workers, max_review_rounds, False, use_tools
        )

    @server.tool(
        description=(
            "Hand one task to the agent team. Returns the finished answer, its "
            "claims and the evidence in one call. Alias of ask."
        )
    )
    async def run_task(
        prompt: str,
        profile: str = "",
        max_workers: int = 4,
        max_review_rounds: int = 2,
        include_baseline: bool = False,
        use_tools: bool = True,
    ) -> dict[str, Any]:
        return await _start_run(
            prompt, profile, max_workers, max_review_rounds, include_baseline, use_tools
        )

    @server.tool(description="Alias of run_task.")
    async def run_team_task(
        prompt: str,
        profile: str = "",
        max_workers: int = 4,
        max_review_rounds: int = 2,
        include_baseline: bool = False,
        use_tools: bool = True,
    ) -> dict[str, Any]:
        return await _start_run(
            prompt, profile, max_workers, max_review_rounds, include_baseline, use_tools
        )

    # ---- status -----------------------------------------------------
    @server.tool(description="Poll a task. Returns stage, progress and any error.")
    async def get_task_status(task_id: str) -> dict[str, Any]:
        stored = run_store.get(task_id)
        if stored is not None:
            return {
                "task_id": task_id,
                "status": stored.status.value,
                "error": stored.error,
                "claims_total": stored.metrics.claims_total,
                "claims_accepted": stored.metrics.claims_accepted,
                "claims_unresolved": stored.metrics.claims_unresolved,
            }
        task = tasks.get(task_id)
        if task is None:
            return {"task_id": task_id, "status": "unknown", "error": "no such task"}
        return {
            "task_id": task_id,
            "status": "running" if not task.done() else "finishing",
            "error": "",
        }

    @server.tool(description="Alias of get_task_status.")
    async def get_run_status(run_id: str) -> dict[str, Any]:
        return await get_task_status(run_id)

    # ---- result -----------------------------------------------------
    @server.tool(description="Fetch the final answer, its claims and the metrics.")
    async def get_task_result(task_id: str) -> dict[str, Any]:
        return _result_payload(run_store, task_id)

    @server.tool(description="Alias of get_task_result.")
    async def get_run_report(run_id: str) -> dict[str, Any]:
        return await get_task_result(run_id)

    # ---- trace ------------------------------------------------------
    @server.tool(
        description=(
            "Show which agent did what: each agent's role, the claims it produced, "
            "and every review issue raised."
        )
    )
    async def get_task_trace(task_id: str) -> dict[str, Any]:
        result = _require(run_store, task_id)
        by_agent: dict[str, dict] = {}
        for claim in result.claims:
            key = claim.originating_agent or "unknown"
            entry = by_agent.setdefault(
                key, {"agent_id": key, "claims": [], "revisions": 0}
            )
            entry["claims"].append(
                {
                    "claim_id": claim.claim_id,
                    "text": claim.text[:200],
                    "status": claim.status.value,
                }
            )
            entry["revisions"] += claim.revision

        # Start from the team that was actually created, so a run whose claims
        # were all rejected still shows who did the work and what they owned.
        agents: list[dict] = []
        for spec in result.agents:
            entry = by_agent.pop(spec.agent_id, None) or {
                "agent_id": spec.agent_id,
                "claims": [],
                "revisions": 0,
            }
            entry["role"] = spec.role
            entry["capability"] = spec.capability
            entry["task_id"] = spec.task_id
            agents.append(entry)
        agents.extend(by_agent.values())

        return {
            "task_id": result.run_id,
            "prompt": result.prompt,
            "profile": result.model_profile,
            "agents": agents,
            "reviews": [
                {
                    "round": r.round,
                    "reviewer": r.reviewer_agent,
                    "issues": [
                        {
                            "claim_id": i.claim_id,
                            "issue_type": i.issue_type.value,
                            "explanation": i.explanation,
                            "responsible_agent": i.responsible_agent,
                        }
                        for i in r.issues
                    ],
                }
                for r in result.reviews
            ],
            "metrics": result.metrics.model_dump(),
        }

    # ---- evidence ---------------------------------------------------
    @server.tool(description="Fetch evidence records for a task, or for one claim.")
    async def get_task_evidence(task_id: str, claim_id: str = "") -> dict[str, Any]:
        result = _require(run_store, task_id)
        index = result.evidence_index()
        if claim_id:
            claim = next((c for c in result.claims if c.claim_id == claim_id), None)
            if claim is None:
                raise ValueError(f"no claim {claim_id} in task {task_id}")
            ids = claim.evidence_ids
        else:
            ids = list(index)

        return {
            "task_id": task_id,
            "claim_id": claim_id or None,
            "evidence": [
                {
                    "evidence_id": index[eid].evidence_id,
                    "kind": index[eid].kind.value,
                    "source_ref": index[eid].source_ref,
                    "excerpt": index[eid].excerpt,
                    "calculation": index[eid].calculation,
                    "inputs": index[eid].inputs,
                    "produced_by": index[eid].produced_by,
                }
                for eid in ids
                if eid in index
            ],
        }

    @server.tool(description="Alias of get_task_evidence.")
    async def get_run_evidence(run_id: str, claim_id: str = "") -> dict[str, Any]:
        return await get_task_evidence(run_id, claim_id)

    # ---- baseline ---------------------------------------------------
    @server.tool(
        description=(
            "Run the same prompt through a single agent, so the team's answer can "
            "be compared against it."
        )
    )
    async def run_single_agent(prompt: str, profile: str = "") -> dict[str, Any]:
        if not prompt.strip():
            raise ValueError("prompt must not be empty")
        try:
            profile_obj, provider = provider_for(profile or None)
        except ProfileError as exc:
            raise ValueError(str(exc)) from exc

        run_id = new_id("base")
        baseline = await run_baseline(
            provider, prompt, run_id, model_profile=profile_obj.name
        )
        run_store.save_baseline(run_id, baseline)
        return {
            "baseline_id": run_id,
            "status": baseline.status.value,
            "profile": profile_obj.name,
            "answer": baseline.answer,
            "metrics": baseline.metrics.model_dump(),
            "error": baseline.error,
        }

    @server.tool(description="Compare a team task against its stored baseline.")
    async def compare_with_baseline(task_id: str) -> dict[str, Any]:
        team = _require(run_store, task_id)
        baseline = run_store.get_baseline(task_id)
        if baseline is None:
            raise ValueError(
                f"no baseline stored for {task_id}; call run_task with "
                "include_baseline=true, or use run_single_agent"
            )
        return compare(team, baseline)

    # ---- control ----------------------------------------------------
    @server.tool(description="Cancel a running task.")
    async def cancel_task(task_id: str) -> dict[str, Any]:
        task = tasks.get(task_id)
        if task is None or task.done():
            return {"task_id": task_id, "cancelled": False, "reason": "not running"}
        task.cancel()
        return {"task_id": task_id, "cancelled": True}

    @server.tool(description="Alias of cancel_task.")
    async def cancel_run(run_id: str) -> dict[str, Any]:
        return await cancel_task(run_id)

    @server.tool(
        description=(
            "Clear stored tasks so the next test starts fresh. Returns how many "
            "records were removed."
        )
    )
    async def reset_demo_data() -> dict[str, Any]:
        removed = 0
        for entry in run_store.list_runs(limit=10_000):
            if run_store.delete(entry["run_id"]):
                removed += 1
        for task in list(tasks.values()):
            if not task.done():
                task.cancel()
        tasks.clear()
        return {"ok": True, "removed": removed}

    @server.tool(description="List recent tasks, newest first.")
    async def list_tasks(limit: int = 20) -> dict[str, Any]:
        limit = max(1, min(int(limit), 100))
        return {"tasks": run_store.list_runs(limit)}

    return server


def _require(store: RunStore, run_id: str) -> RunResult:
    result = store.get(run_id)
    if result is None:
        raise ValueError(f"no such task: {run_id}")
    return result


def main() -> None:
    from .dotenv import load_dotenv

    load_dotenv(".env")
    transport = os.environ.get("COC_TRANSPORT", "stdio")
    build_server().run(transport=transport)


if __name__ == "__main__":
    main()
