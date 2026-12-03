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
import html
import json
import os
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


def _page() -> str:
    suggestions = "".join(
        f'<button class="chip" data-q="{html.escape(q)}">{html.escape(q)}</button>'
        for q in SUGGESTIONS
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chain of Command</title>
<style>
  :root {{
    --ink: #14161a; --body: #4a5058; --quiet: #8a9099;
    --rule: #e4e1da; --paper: #fbfaf7; --panel: #ffffff;
    --accent: #1a6b58; --accent-soft: #e8f2ee;
    --warn: #a8442a; --warn-soft: #fbeee9;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: var(--paper); color: var(--body);
    font: 16px/1.55 -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .wrap {{ max-width: 860px; margin: 0 auto; padding: 56px 24px 96px; }}
  header {{ border-bottom: 1px solid var(--rule); padding-bottom: 24px; margin-bottom: 32px; }}
  h1 {{
    margin: 0 0 8px; font-size: 34px; line-height: 1.1; letter-spacing: -0.02em;
    color: var(--ink); font-weight: 700;
  }}
  .sub {{ margin: 0; color: var(--quiet); font-size: 15px; }}
  .badge {{
    display: inline-block; margin-top: 14px; padding: 3px 10px; border-radius: 999px;
    background: var(--accent-soft); color: var(--accent);
    font-size: 12px; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase;
  }}
  form {{ display: flex; gap: 10px; margin-bottom: 14px; }}
  input[type=text] {{
    flex: 1; padding: 14px 16px; font-size: 16px; font-family: inherit;
    border: 1px solid var(--rule); border-radius: 8px; background: var(--panel);
    color: var(--ink); outline: none;
  }}
  input[type=text]:focus {{ border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }}
  button {{
    padding: 14px 22px; font-size: 15px; font-weight: 600; font-family: inherit;
    border: none; border-radius: 8px; background: var(--accent); color: #fff;
    cursor: pointer;
  }}
  button:disabled {{ opacity: 0.5; cursor: default; }}
  .chips {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 32px; }}
  .chip {{
    padding: 7px 13px; font-size: 13px; font-weight: 500;
    background: var(--panel); color: var(--body);
    border: 1px solid var(--rule); border-radius: 999px; cursor: pointer;
  }}
  .chip:hover {{ border-color: var(--accent); color: var(--accent); }}
  #out {{ display: none; }}
  .card {{
    background: var(--panel); border: 1px solid var(--rule);
    border-radius: 10px; padding: 24px; margin-bottom: 18px;
  }}
  .card h2 {{
    margin: 0 0 14px; font-size: 12px; font-weight: 700; letter-spacing: 0.1em;
    text-transform: uppercase; color: var(--quiet);
  }}
  .answer {{ font-size: 17px; line-height: 1.65; color: var(--ink); white-space: pre-wrap; }}
  .answer .cite {{ color: var(--accent); font-weight: 700; }}
  .claim {{ border-left: 3px solid var(--accent); padding: 2px 0 2px 16px; margin-bottom: 20px; }}
  .claim.unresolved {{ border-left-color: var(--warn); }}
  .claim .text {{ color: var(--ink); margin-bottom: 8px; }}
  .claim .meta {{ font-size: 12px; color: var(--quiet); margin-bottom: 8px; }}
  .claim .meta .tag {{
    display: inline-block; padding: 1px 8px; border-radius: 999px; margin-right: 8px;
    background: var(--accent-soft); color: var(--accent); font-weight: 600;
    text-transform: uppercase; letter-spacing: 0.05em;
  }}
  .claim.unresolved .meta .tag {{ background: var(--warn-soft); color: var(--warn); }}
  .ev {{ background: var(--paper); border: 1px solid var(--rule); border-radius: 6px; padding: 12px 14px; }}
  .ev .src {{ font-family: ui-monospace, Consolas, monospace; font-size: 12px; color: var(--accent); margin-bottom: 6px; word-break: break-all; }}
  .ev .ex {{ font-size: 13px; color: var(--body); }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 16px; }}
  .stat .n {{ font-size: 26px; font-weight: 700; color: var(--ink); font-variant-numeric: tabular-nums; }}
  .stat .k {{ font-size: 12px; color: var(--quiet); }}
  .agent {{ display: flex; justify-content: space-between; padding: 9px 0; border-bottom: 1px solid var(--rule); font-size: 14px; }}
  .agent:last-child {{ border-bottom: none; }}
  .agent .r {{ color: var(--ink); }}
  .agent .c {{ color: var(--quiet); font-variant-numeric: tabular-nums; }}
  .err {{ background: var(--warn-soft); border: 1px solid #eccfc7; color: var(--warn); padding: 16px; border-radius: 8px; }}
  .spin {{ display: inline-block; width: 14px; height: 14px; border: 2px solid rgba(255,255,255,.4); border-top-color: #fff; border-radius: 50%; animation: s .7s linear infinite; vertical-align: -2px; margin-right: 8px; }}
  @keyframes s {{ to {{ transform: rotate(360deg); }} }}
  footer {{ margin-top: 48px; padding-top: 20px; border-top: 1px solid var(--rule); font-size: 13px; color: var(--quiet); }}
  footer code {{ font-family: ui-monospace, Consolas, monospace; color: var(--accent); }}
  @media (max-width: 560px) {{
    .wrap {{ padding: 32px 16px 64px; }}
    h1 {{ font-size: 26px; }}
    form {{ flex-direction: column; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>Chain of Command</h1>
    <p class="sub">One question in. A team of agents researches it, and every sentence in the answer is either backed by a source or labelled unresolved.</p>
    <span class="badge">No login · no key · no token</span>
  </header>

  <form id="f">
    <input id="q" type="text" placeholder="Ask a factual question…" autocomplete="off" maxlength="2000">
    <button id="go" type="submit">Run the team</button>
  </form>
  <div class="chips">{suggestions}</div>

  <div id="out"></div>

  <footer>
    This page calls the same runtime as the MCP endpoint at <code>/mcp</code>.
    Any MCP client can use it with no credential.
  </footer>
</div>

<script>
const f = document.getElementById('f');
const q = document.getElementById('q');
const go = document.getElementById('go');
const out = document.getElementById('out');

document.querySelectorAll('.chip').forEach(c => {{
  c.addEventListener('click', () => {{ q.value = c.dataset.q; f.requestSubmit(); }});
}});

function esc(s) {{
  return String(s).replace(/[&<>"']/g, m => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}})[m]);
}}

function cite(text) {{
  return esc(text).replace(/\\[(\\d+)\\]/g, '<span class="cite">[$1]</span>');
}}

function render(d) {{
  const m = d.metrics || {{}};
  const claims = (d.claims || []).map(c => {{
    const ev = (c.evidence || []).map(e => `
      <div class="ev">
        <div class="src">${{esc(e.source)}}</div>
        <div class="ex">${{esc(e.excerpt)}}</div>
      </div>`).join('');
    return `
      <div class="claim ${{c.status === 'accepted' ? '' : 'unresolved'}}">
        <div class="meta"><span class="tag">${{esc(c.status)}}</span>${{esc(c.type)}}</div>
        <div class="text">${{esc(c.text)}}</div>
        ${{ev}}
      </div>`;
  }}).join('');

  const agents = (d.agents || []).map(a => `
    <div class="agent"><span class="r">${{esc(a.role)}}</span><span class="c">${{a.claims}} claim${{a.claims === 1 ? '' : 's'}}</span></div>
  `).join('');

  out.innerHTML = `
    <div class="card">
      <h2>Answer</h2>
      <div class="answer">${{cite(d.answer || '(no answer)')}}</div>
    </div>
    <div class="card">
      <h2>Claims and their evidence (${{(d.claims || []).length}})</h2>
      ${{claims || '<p>No claims survived review.</p>'}}
    </div>
    <div class="card">
      <h2>The team</h2>
      ${{agents || '<p>No agents recorded.</p>'}}
    </div>
    <div class="card">
      <h2>This run</h2>
      <div class="grid">
        <div class="stat"><div class="n">${{m.agents_created ?? 0}}</div><div class="k">agents</div></div>
        <div class="stat"><div class="n">${{m.tool_calls ?? 0}}</div><div class="k">tool calls</div></div>
        <div class="stat"><div class="n">${{m.claims_accepted ?? 0}}/${{m.claims_total ?? 0}}</div><div class="k">claims accepted</div></div>
        <div class="stat"><div class="n">${{(m.wall_clock_seconds ?? 0).toFixed(2)}}s</div><div class="k">wall clock</div></div>
      </div>
    </div>`;
  out.style.display = 'block';
}}

f.addEventListener('submit', async (e) => {{
  e.preventDefault();
  const prompt = q.value.trim();
  if (!prompt) return;
  go.disabled = true;
  go.innerHTML = '<span class="spin"></span>Running…';
  out.style.display = 'none';
  try {{
    const r = await fetch('/api/run', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{prompt}})
    }});
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
    render(d);
  }} catch (err) {{
    out.innerHTML = '<div class="err">' + esc(err.message) + '</div>';
    out.style.display = 'block';
  }} finally {{
    go.disabled = false;
    go.textContent = 'Run the team';
  }}
}});
</script>
</body>
</html>"""


async def page(request: Request) -> HTMLResponse:
    return HTMLResponse(_page())
