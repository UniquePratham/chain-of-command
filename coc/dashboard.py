"""Read-only HTML dashboard.

Judges should be able to see a run without reading JSON. This renders the run
store to a single self-contained HTML file: no server, no JavaScript framework,
no external assets.

Every number shown is read from the stored run, not recomputed from a different
source, so the page cannot drift from the data.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

from .models import ClaimStatus, RunResult
from .store import RunStore

_CSS = """
:root {
  --bg: #0f1115; --panel: #171a21; --line: #262b36;
  --text: #e6e9ef; --muted: #9aa3b2; --accent: #6ee7b7;
  --warn: #fbbf24; --bad: #f87171; --good: #34d399;
}
* { box-sizing: border-box; }
body {
  margin: 0; padding: 32px 24px 64px;
  background: var(--bg); color: var(--text);
  font: 15px/1.6 -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}
h1 { font-size: 22px; margin: 0 0 4px; letter-spacing: -0.01em; }
h2 { font-size: 15px; margin: 32px 0 10px; color: var(--muted);
     text-transform: uppercase; letter-spacing: 0.08em; font-weight: 600; }
.sub { color: var(--muted); font-size: 13px; margin-bottom: 24px; }
.wrap { max-width: 1080px; margin: 0 auto; }
.panel { background: var(--panel); border: 1px solid var(--line);
         border-radius: 10px; padding: 18px 20px; margin-bottom: 14px; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
        gap: 12px; }
.stat { background: var(--panel); border: 1px solid var(--line);
        border-radius: 10px; padding: 14px 16px; }
.stat .k { color: var(--muted); font-size: 11px; text-transform: uppercase;
           letter-spacing: 0.07em; }
.stat .v { font-size: 22px; font-weight: 600; margin-top: 4px;
           font-variant-numeric: tabular-nums; }
.answer { white-space: pre-wrap; }
.claim { border-left: 3px solid var(--line); padding: 10px 0 10px 14px;
         margin-bottom: 10px; }
.claim.accepted { border-left-color: var(--good); }
.claim.unresolved { border-left-color: var(--warn); }
.claim.rejected { border-left-color: var(--bad); }
.badge { display: inline-block; font-size: 11px; padding: 1px 8px;
         border-radius: 999px; border: 1px solid var(--line);
         color: var(--muted); margin-right: 8px; vertical-align: 1px; }
.badge.accepted { color: var(--good); border-color: #1f5f47; }
.badge.unresolved { color: var(--warn); border-color: #6b5314; }
.badge.rejected { color: var(--bad); border-color: #6b2020; }
.ev { font-size: 13px; color: var(--muted); margin-top: 6px; }
.ev code { color: var(--accent); word-break: break-all; }
.excerpt { font-size: 13px; color: #c3cad6; background: #12151b;
           border: 1px solid var(--line); border-radius: 6px;
           padding: 8px 10px; margin-top: 6px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 7px 10px; border-bottom: 1px solid var(--line); }
th { color: var(--muted); font-weight: 600; font-size: 11px;
     text-transform: uppercase; letter-spacing: 0.06em; }
td.num { text-align: right; font-variant-numeric: tabular-nums; }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.empty { color: var(--muted); font-style: italic; }
"""


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _stat(label: str, value: object) -> str:
    return f'<div class="stat"><div class="k">{_esc(label)}</div><div class="v">{_esc(value)}</div></div>'


def render_run(result: RunResult) -> str:
    m = result.metrics
    index = result.evidence_index()

    stats = "".join(
        [
            _stat("status", result.status.value),
            _stat("profile", result.model_profile),
            _stat("agents", m.agents_created),
            _stat("model calls", m.model_calls),
            _stat("tool calls", m.tool_calls),
            _stat("tokens", m.total_tokens),
            _stat("wall clock", f"{m.wall_clock_seconds:.1f}s"),
            _stat("claims accepted", f"{m.claims_accepted}/{m.claims_total}"),
        ]
    )

    if m.injection_attempts:
        stats += _stat("injection attempts", m.injection_attempts)

    claims_html = []
    for claim in result.claims:
        status = claim.status.value
        evidence_html = []
        for eid in claim.evidence_ids:
            ev = index.get(eid)
            if ev is None:
                evidence_html.append(
                    f'<div class="ev">missing evidence <code>{_esc(eid)}</code></div>'
                )
                continue
            body = ev.excerpt or ev.calculation
            evidence_html.append(
                f'<div class="ev">source <code>{_esc(ev.source_ref)}</code>'
                f'<div class="excerpt">{_esc(body[:400])}</div></div>'
            )
        claims_html.append(
            f'<div class="claim {status}">'
            f'<span class="badge {status}">{_esc(status)}</span>'
            f'<span class="badge">{_esc(claim.claim_type.value)}</span>'
            f"{_esc(claim.text)}"
            f"{''.join(evidence_html)}"
            f"</div>"
        )

    reviews_html = []
    for review in result.reviews:
        rows = "".join(
            f"<tr><td>{_esc(i.issue_type.value)}</td>"
            f"<td>{_esc(i.explanation[:160])}</td>"
            f"<td>{_esc(i.responsible_agent)}</td></tr>"
            for i in review.issues
        )
        reviews_html.append(
            f'<div class="panel"><strong>Round {review.round}</strong>'
            f'<table><thead><tr><th>issue</th><th>explanation</th>'
            f"<th>agent</th></tr></thead><tbody>{rows}</tbody></table></div>"
        )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Run {_esc(result.run_id)}</title><style>{_CSS}</style></head>
<body><div class="wrap">
<h1>Chain of Command</h1>
<div class="sub">{_esc(result.run_id)} &middot; {_esc(result.prompt[:160])}</div>
<div class="grid">{stats}</div>

<h2>Answer</h2>
<div class="panel answer">{_esc(result.answer) or '<span class="empty">no answer asserted</span>'}</div>

<h2>Claims and evidence ({len(result.claims)})</h2>
{''.join(claims_html) or '<div class="empty">no claims recorded</div>'}

<h2>Review rounds ({len(result.reviews)})</h2>
{''.join(reviews_html) or '<div class="empty">no issues raised</div>'}
</div></body></html>"""


def render_index(store: RunStore, limit: int = 50) -> str:
    runs = store.list_runs(limit)
    rows = "".join(
        f'<tr><td><a href="{_esc(r["run_id"])}.html">{_esc(r["run_id"])}</a></td>'
        f'<td>{_esc(r["prompt"][:90])}</td>'
        f'<td>{_esc(r["status"])}</td>'
        f'<td>{_esc(r["model_profile"])}</td>'
        f'<td>{_esc(r["created_at"][:19])}</td></tr>'
        for r in runs
    )
    body = (
        f"<table><thead><tr><th>run</th><th>prompt</th><th>status</th>"
        f"<th>profile</th><th>created</th></tr></thead><tbody>{rows}</tbody></table>"
        if runs
        else '<div class="empty">no runs recorded yet</div>'
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chain of Command runs</title><style>{_CSS}</style></head>
<body><div class="wrap">
<h1>Chain of Command</h1>
<div class="sub">{len(runs)} run(s) in the store</div>
<div class="panel">{body}</div>
</div></body></html>"""


def write_dashboard(store: RunStore, out_dir: str | Path, limit: int = 50) -> Path:
    """Render the index and one page per run. Returns the index path."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    for entry in store.list_runs(limit):
        result = store.get(entry["run_id"])
        if result is None:
            continue
        (out / f"{entry['run_id']}.html").write_text(
            render_run(result), encoding="utf-8"
        )

    index_path = out / "index.html"
    index_path.write_text(render_index(store, limit), encoding="utf-8")
    return index_path


def export_run_json(result: RunResult, path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(result.model_dump(mode="json"), indent=2), encoding="utf-8"
    )
    return target
