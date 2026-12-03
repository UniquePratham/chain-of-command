"""A browser UI for the public endpoint.

The submission rules require an MCP endpoint, and an MCP endpoint is not
something a person can use. A judge who opens the URL should be able to type a
question and see the answer, its citations and the trace without installing a
client or clicking through an inspector.

This module serves that page at `/`, and a small JSON API at `/api/run` that the
page calls. The API runs the same TeamRuntime the MCP tools use, so the page and
the endpoint cannot drift apart.
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any

from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse

from .models import RunStatus
from .profiles import ProfileError, provider_for
from .runtime import RunLimits, TeamRuntime
from .store import RunStore
from .tools import ToolBox

# A demo page must not hang. The keyless profile answers in about a second; a
# model-backed profile can take longer, so the cap is generous but finite.
DEMO_TIMEOUT_SECONDS = float(os.environ.get("COC_DEMO_TIMEOUT", "90"))

SUGGESTIONS = [
    "What is a Bloom filter and what is it used for?",
    "What is a write-ahead log and why does it matter after a crash?",
    "Compare Bloom filters and cuckoo filters for a cache layer.",
    "What is the CAP theorem?",
]


async def run_demo(prompt: str, store: RunStore, profile: str = "") -> dict[str, Any]:
    """Run one task and return everything the page needs to render it."""
    if not prompt.strip():
        raise ValueError("prompt must not be empty")

    profile_obj, provider = provider_for(profile or None)
    runtime = TeamRuntime(
        provider,
        limits=RunLimits(max_workers=4, max_review_rounds=2),
        model_profile=profile_obj.name,
        toolbox=ToolBox(),
    )

    result = await asyncio.wait_for(runtime.run(prompt, "demo"), timeout=DEMO_TIMEOUT_SECONDS)
    store.save(result)

    evidence = result.evidence_index()
    claims = []
    for claim in result.claims:
        claims.append(
            {
                "text": claim.text,
                "status": claim.status.value,
                "type": claim.claim_type.value,
                "agent": claim.originating_agent or "",
                "revision": claim.revision,
                "evidence": [
                    {
                        "source": evidence[eid].source_ref,
                        "excerpt": evidence[eid].excerpt[:400],
                    }
                    for eid in claim.evidence_ids
                    if eid in evidence
                ],
            }
        )

    agents = [
        {
            "role": spec.role,
            "capability": spec.capability,
            "claims": sum(1 for c in result.claims if c.originating_agent == spec.agent_id),
        }
        for spec in result.agents
    ]

    return {
        "status": result.status.value,
        "profile": result.model_profile,
        "answer": result.answer,
        "claims": claims,
        "agents": agents,
        "reviews": [
            {
                "round": r.round,
                "issues": [
                    {
                        "claim_id": i.claim_id,
                        "type": i.issue_type.value,
                        "explanation": i.explanation,
                    }
                    for i in r.issues
                ],
            }
            for r in result.reviews
        ],
        "metrics": result.metrics.model_dump(),
        "error": result.error,
    }


async def api_run(request: Request) -> JSONResponse:
    """POST {"prompt": "...", "profile": "..."} -> the run, as JSON."""
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001 - a malformed body is a client error
        return JSONResponse({"error": "body must be JSON"}, status_code=400)

    prompt = str(body.get("prompt", "")).strip()
    if not prompt:
        return JSONResponse({"error": "prompt is required"}, status_code=400)
    if len(prompt) > 2000:
        return JSONResponse({"error": "prompt is too long (2000 chars max)"}, status_code=400)

    store: RunStore = request.app.state.coc_store
    try:
        payload = await run_demo(prompt, store, str(body.get("profile", "")))
    except ProfileError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except asyncio.TimeoutError:
        return JSONResponse(
            {"error": f"the run exceeded {DEMO_TIMEOUT_SECONDS:.0f}s"}, status_code=504
        )
    except Exception as exc:  # noqa: BLE001 - surfaced to the page, not swallowed
        return JSONResponse({"error": f"{type(exc).__name__}: {exc}"}, status_code=500)

    return JSONResponse(payload)


async def api_health(request: Request) -> JSONResponse:
    return JSONResponse({"ok": True})


_TEMPLATE = Path(__file__).with_name("templates") / "demo.html"


def _page() -> str:
    """Render the demo page, injecting the suggestion list as JSON."""
    template = _TEMPLATE.read_text(encoding="utf-8")
    return template.replace("__SUGGESTIONS__", json.dumps(SUGGESTIONS))

async def page(request: Request) -> HTMLResponse:
    return HTMLResponse(_page())
