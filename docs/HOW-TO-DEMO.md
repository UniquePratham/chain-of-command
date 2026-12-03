# How to use Chain of Command — a step-by-step demo guide

Written for someone who has never seen the project. Every command here was run
and its output pasted in, so nothing is guessed.

**What it is, in one sentence:** you give it one question, it builds a small team
of agents to research it, and every sentence in the answer is either backed by a
source you can click or explicitly labelled unresolved.

---

## Contents

1. [Before you start](#1-before-you-start)
2. [The 60-second demo (no install)](#2-the-60-second-demo-no-install)
3. [The 5-minute demo (local CLI)](#3-the-5-minute-demo-local-cli)
4. [The MCP demo (what the judges do)](#4-the-mcp-demo-what-the-judges-do)
5. [The dashboard](#5-the-dashboard)
6. [The team-vs-single-agent comparison](#6-the-team-vs-single-agent-comparison)
7. [What to say while it runs](#7-what-to-say-while-it-runs)
8. [Troubleshooting](#8-troubleshooting)
9. [Command reference](#9-command-reference)

---

## 1. Before you start

You need **one** of these, depending on how deep you want to go:

| Path | Needs | Time |
|---|---|---|
| Just show it working | a browser | 1 min |
| Run it locally | Python 3.12+ | 5 min |
| Connect an AI assistant to it | an MCP client | 2 min |

**The live endpoint is already deployed.** Nothing to install for the first demo:

```
https://chain-of-command-sandy.vercel.app
```

Check it is alive before you present.

**Windows PowerShell** — use `curl.exe`, not `curl`. In Windows PowerShell 5.1,
`curl` is an alias for `Invoke-WebRequest`, which has no `-s` flag, so the
command silently asks you for a `Uri` instead of running:

```powershell
curl.exe -s https://chain-of-command-sandy.vercel.app/healthz
```

Or, without curl at all:

```powershell
Invoke-RestMethod https://chain-of-command-sandy.vercel.app/healthz
```

**macOS / Linux / Git Bash:**

```bash
curl -s https://chain-of-command-sandy.vercel.app/healthz
```

Expected, from any of them:

```json
{"ok":true}
```

If that fails, the deployment is down. See [Troubleshooting](#8-troubleshooting).

---

## 2. The 60-second demo (no install)

This is the demo to use if you have nothing but a browser.

### Step 1 — prove it is live and needs no key

Open this URL in a browser:

```
https://chain-of-command-sandy.vercel.app
```

You get:

```json
{
  "service": "chain-of-command",
  "status": "ok",
  "mcp_endpoint": "/mcp",
  "transport": "streamable-http",
  "auth": "none",
  "default_profile": "keyless"
}
```

**Say:** *"That's the whole auth story — `auth: none`. No login, no key, no token."*

### Step 2 — connect to the endpoint

There is **no hosted inspector you can just open in a browser**. The official
MCP Inspector runs locally. Start it:

```bash
npx @modelcontextprotocol/inspector
```

It prints a URL like `http://localhost:6274` and opens it. In the page:

1. **Transport Type:** `Streamable HTTP`
2. **URL:** `https://chain-of-command-sandy.vercel.app/mcp`
3. Click **Connect**
4. You should see **18 tools** listed

> **If `npx` is slow or blocked**, skip the inspector entirely and use the
> Python client in [section 4](#4-the-mcp-demo-what-the-judges-do). It is the
> same connection, and it is the one used to verify this endpoint.

### Step 3 — call `run_task`

Pick `run_task` from the tool list and pass:

```json
{
  "prompt": "What is a write-ahead log and why does it matter after a crash?"
}
```

You get back immediately:

```json
{
  "task_id": "run_1baad54c6a11",
  "status": "completed",
  "profile": "keyless",
  "model": "tool-grounded (no model key required)"
}
```

### Step 4 — call `get_task_result`

Pass the `task_id` you just got:

```json
{ "task_id": "run_1baad54c6a11" }
```

You get the answer with numbered citations:

```
In computer science, write-ahead logging is a family of techniques for providing
atomicity and durability in database systems. A write ahead log is an append-only
auxiliary disk-resident structure used for crash and transaction recovery. [1]

ARIES: a transaction recovery method supporting fine-granularity locking and
partial rollbacks using write-ahead logging (1992): DB2 TM, IMS, and Tandem TM
systems. [2]
```

**Say:** *"Every `[1]` and `[2]` maps to a stored source. Nothing here is asserted without one."*

### Step 5 — call `get_task_trace`

Same `task_id`. You get:

```json
{
  "agents": [
    { "role": "research specialist for: Encyclopedic background", "claims": [] },
    { "role": "research specialist for: Scholarly sources", "claims": [ ... ] }
  ],
  "metrics": {
    "agents_created": 2,
    "tool_calls": 10,
    "claims_total": 2,
    "claims_accepted": 2,
    "review_rounds": 1,
    "wall_clock_seconds": 0.75
  }
}
```

**Say:** *"Two agents, ten tool calls, two claims, both accepted, under a second. And the trace names which agent owned which claim."*

That is the whole demo. **60 seconds.**

---

## 3. The 5-minute demo (local CLI)

Use this when you want to show the code, not just the endpoint.

### Step 1 — install

```bash
cd chain_of_command
pip install -r requirements.txt
```

### Step 2 — see the profiles

```bash
python -m coc.cli profiles
```

Output:

```
name         provider             model                                          key
--------------------------------------------------------------------------------------------
keyless      keyless              tool-grounded (no model key required)          n/a
mock         mock                 deterministic-mock                             n/a
replay       replay               recorded: nvidia/nemotron-3-ultra-550b-a55b:fr  n/a
small        openai-compatible    nvidia/nemotron-3-ultra-550b-a55b:free         yes
strong       openai-compatible    openrouter/free                                yes
```

**Say:** *"`keyless` is the default and needs no key. The model-backed profiles exist and are wired, but the thing a judge calls is retrieval plus verification."*

### Step 3 — run one task

```bash
python -m coc.cli run "What is a write-ahead log and why does it matter after a crash?"
```

Real output:

```
run_id      : run_2ed8ab33ad08
status      : completed
profile     : keyless
agents      : 2
messages    : 2
model calls : 5
tool calls  : 10  (evidence from tools: 0)
tokens      : 0
wall clock  : 5.93s
claims      : 2 total, 2 accepted, 0 unresolved
reviews     : 1 round(s)

ANSWER
------------------------------------------------------------
In computer science, write-ahead logging is a family of techniques for providing
atomicity and durability in database systems. A write ahead log is an append-only
auxiliary disk-resident structure used for crash and transaction recovery. [1]
ARIES: a transaction recovery method supporting fine-granularity locking and
partial rollbacks using write-ahead logging (1992): DB2 TM, IMS, and Tandem TM
systems. [2]
```

**Point at:** `claims : 2 total, 2 accepted, 0 unresolved`. That line is the product.

### Step 4 — run the tests

```bash
python -m pytest
```

Output:

```
141 passed in 24.91s
```

**Say:** *"141 tests. Several of them exist because deploying found bugs the tests didn't."*

### Step 5 — run the submission validator

```bash
python scripts/validate_submission.py https://chain-of-command-sandy.vercel.app
```

Output ends with:

```
47/47 checks passed
All checks passed.
```

**Say:** *"That's the same check the judges' rules describe, run against the live URL."*

---

## 4. The MCP demo (what the judges do)

The submission rules require a public MCP endpoint. This is how a judge connects.

### Option A — Claude Desktop

Edit your config file:

- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`

Add:

```json
{
  "mcpServers": {
    "chain-of-command": {
      "type": "http",
      "url": "https://chain-of-command-sandy.vercel.app/mcp"
    }
  }
}
```

Restart Claude Desktop. You should see the tools appear.

Then type:

> Use chain-of-command to research what a write-ahead log is, and show me which agent did what.

### Option B — VS Code

Add to `.vscode/mcp.json` in any workspace:

```json
{
  "servers": {
    "chain-of-command": {
      "type": "http",
      "url": "https://chain-of-command-sandy.vercel.app/mcp"
    }
  }
}
```

### Option C — Python client

This is the exact script used to verify the endpoint:

```python
import asyncio, json
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "https://chain-of-command-sandy.vercel.app/mcp"

async def main():
    async with streamable_http_client(URL) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()

            tools = await s.list_tools()
            print("tools:", len(tools.tools))          # 18

            res = await s.call_tool("run_task", {"prompt": "What is a Bloom filter?"})
            tid = json.loads(res.content[0].text)["task_id"]

            out = await s.call_tool("get_task_result", {"task_id": tid})
            d = json.loads(out.content[0].text)
            print("status:", d["status"], "| claims:", len(d["claims"]))
            print("answer:", d["answer"][:120])

asyncio.run(main())
```

Real output:

```
tools: 18
status: completed | claims: 2
answer: In computing, a Bloom filter is a space-efficient probabilistic data structure, conceived by Burton Howard Bloom in 1970
```

### The five tools the brief names

| Tool | What it does |
|---|---|
| `run_task` | Hand the team one task, get a task id |
| `get_task_status` | Poll until it finishes |
| `get_task_result` | The answer, its claims, and the metrics |
| `get_task_trace` | Which agent did what, and which claims were rejected |
| `run_single_agent` | The same prompt with one agent, for comparison |

Plus 13 more: `get_task_evidence`, `compare_with_baseline`, `reset_demo_data`,
`health`, `list_tasks`, `list_model_profiles`, `list_tools_available`,
`cancel_task`, `cancel_run`, `get_run_status`, `get_run_report`,
`get_run_evidence`, `run_team_task`.

---

## 5. The dashboard

The dashboard is generated from the run store — it is not hand-written HTML.

```bash
python -m coc.cli dashboard
```

Output:

```
wrote artifacts\dashboard\index.html (2 run page(s))
```

Open `artifacts/dashboard/index.html` in a browser.

You see, per run:

- the answer with its citation markers
- every claim, with `accepted` or `unresolved` and its evidence id
- the source URL and the stored excerpt behind each claim
- the review table: which claim was rejected, why, and which agent was asked to fix it

**Say:** *"This is read back from the database, not typed. If a claim had no evidence it would say unresolved here."*

---

## 6. The team-vs-single-agent comparison

The brief asks one question: on the same prompt, does the team beat a single
agent? This command runs both.

```bash
python -m coc.cli compare "What is a Bloom filter?"
```

Real output (trimmed):

```json
{
  "baseline": {
    "status": "completed",
    "model_calls": 1,
    "wall_clock_seconds": 1.9
  },
  "cost_ratio": {
    "model_calls": 5.0,
    "wall_clock": 1.3
  },
  "note": "The baseline produces no claim/evidence records, so evidence coverage
           is not comparable across the two arms. Quality must be scored blind
           by a rubric, not inferred from these counters."
}
```

**Be honest here.** The team used **5× the model calls**. That is the cost. The
benefit is that the team's output carries claim/evidence records and the
baseline's does not.

**Say:** *"We report the cost either way, including when the team used more. The quality comparison needs a human score — that's the missing input, and we say so."*

To generate the blind grading sheet:

```bash
python -m coc.cli grade <run_id>
```

This writes two files: a sheet with arms labelled A and B, and a separate key
file. Score the sheet without opening the key.

---

## 7. What to say while it runs

A 60-second narration that matches the demo above.

| When | Say |
|---|---|
| Opening the health URL | "Live, public, no key. `auth: none`." |
| Listing tools | "Eighteen tools. The brief names five; we expose the rest so a judge can inspect evidence and compare against a baseline." |
| Calling `run_task` | "One prompt in. It plans, builds a team, and runs the workers in parallel." |
| Showing the answer | "Every bracket is a stored source. Nothing here is asserted without one." |
| Showing the trace | "Two agents, ten tool calls, two claims, both accepted, under a second. The trace names which agent owned which claim." |
| Showing the dashboard | "Read back from the run store. A claim with no evidence would say unresolved here." |
| Closing | "A team of agents is worth its cost only when its work can be checked." |

---

## 8. Troubleshooting

### `{"ok":true}` does not come back

The deployment is down. Redeploy:

```bash
cd chain_of_command
npx vercel deploy --prod --yes
```

Then re-check:

```powershell
curl.exe -s https://chain-of-command-sandy.vercel.app/healthz
```

### `421 Invalid Host header`

The MCP SDK rejects a Host header it does not recognise. The deployment sets
`COC_ALLOWED_HOSTS` to allow its own domain. If you move to a new host, add that
host to the variable.

### `run_task` returns `pending` and never finishes

On a serverless host the process freezes after the response, so a background task
is killed. The deployment sets `COC_INLINE_RUNS=1`, which awaits the run inside
the request. If you deploy elsewhere, set it too.

### The answer says "No claim survived review"

The retrieval found nothing relevant for that prompt. Try a factual question
with a well-known subject:

- ✅ "What is a Bloom filter?"
- ✅ "What is a write-ahead log?"
- ❌ "Write me a poem about databases" (not a factual question)

### `ModuleNotFoundError: No module named 'coc'`

Run from the project root, or set the path:

```bash
cd chain_of_command
export PYTHONPATH=$(pwd)     # Windows: $env:PYTHONPATH = (Get-Location).Path
```

### Tests fail with a timeout

Raise the timeout; do not change the assertions:

```bash
python -m pytest --timeout=120
```

---

## 9. Command reference

### CLI

| Command | What it does |
|---|---|
| `python -m coc.cli profiles` | List model profiles and whether each needs a key |
| `python -m coc.cli run "<prompt>"` | Run the team on one prompt |
| `python -m coc.cli run "<prompt>" --profile mock` | Same, with the deterministic mock |
| `python -m coc.cli compare "<prompt>"` | Team vs single-agent baseline |
| `python -m coc.cli bench` | Cross-domain benchmark |
| `python -m coc.cli grade <run_id>` | Emit a blind A/B grading sheet |
| `python -m coc.cli dashboard` | Render the run store to HTML |
| `python -m coc.cli serve --transport streamable-http` | Start the MCP server locally |

### Scripts

| Command | What it does |
|---|---|
| `python -m pytest` | 141 tests |
| `python scripts/validate_submission.py <url>` | 47 submission checks against a live URL |
| `python scripts/collect_facts.py` | Re-measure the numbers used in the deck |
| `node scripts/build_deck.js` | Rebuild the deck (older generator) |

### Environment variables

| Variable | Default | What it does |
|---|---|---|
| `COC_PROFILE` | `keyless` | Which model profile to use |
| `COC_DB` | `coc_runs.db` | Where runs are stored |
| `COC_TRANSPORT` | `stdio` | `stdio`, `sse`, or `streamable-http` |
| `COC_STATELESS_HTTP` | `1` | No session between requests (serverless) |
| `COC_INLINE_RUNS` | `0` | Await the run inside the request (serverless) |
| `COC_ALLOWED_HOSTS` | *(empty)* | Comma-separated Host allowlist |
| `OPENROUTER_API_KEY` | *(unset)* | Only needed for the `small`/`strong` profiles |

---

## The one thing to remember

If you forget every command above, remember this.

**Windows PowerShell:**

```powershell
curl.exe -s https://chain-of-command-sandy.vercel.app/healthz
```

**macOS / Linux:**

```bash
curl -s https://chain-of-command-sandy.vercel.app/healthz
```

If that returns `{"ok":true}`, the thing is live and you can demo it. Everything
else is detail.
