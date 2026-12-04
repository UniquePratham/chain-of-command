# How to demo Chain of Command

Written for someone who has never seen the project. Every command and every
output below was run before it was written down.

**What it is, in one sentence:** you ask one question, a small team of agents
researches it, and every sentence in the answer is either backed by a source you
can read or explicitly labelled unresolved.

---

## Contents

1. [The 60-second demo — open the URL](#1-the-60-second-demo--open-the-url)
2. [What to point at, and what to say](#2-what-to-point-at-and-what-to-say)
3. [The 3-minute demo — the evidence](#3-the-3-minute-demo--the-evidence)
4. [The MCP demo — for a technical judge](#4-the-mcp-demo--for-a-technical-judge)
5. [The local demo — if you want to show the code](#5-the-local-demo--if-you-want-to-show-the-code)
6. [Cross-questions](#6-cross-questions)
7. [Troubleshooting](#7-troubleshooting)
8. [Command reference](#8-command-reference)

---

## 1. The 60-second demo — open the URL

**There is nothing to install. There is no inspector to configure. There is no
key to paste.**

Open this in a browser:

```
https://chain-of-command-sandy.vercel.app
```

You get a chat interface. Type a question, press Enter, and the answer appears
with numbered citations.

That is the demo. Everything below is how to make it land.

### What NOT to do

Do not open MCP Inspector as your **opening move**. The demo is the URL above:
type a question, get a checked answer. The Inspector is for the follow-up
question *"but is it really an MCP server?"* — and when you do open it, import
the config file rather than typing a URL into a form. See
[section 4](#4-the-mcp-demo--for-a-technical-judge).

### Before you present, check it is alive

**Windows PowerShell** — use `curl.exe`, not `curl`. In Windows PowerShell 5.1,
`curl` is an alias for `Invoke-WebRequest`, which has no `-s` flag, so the
command silently asks you for a `Uri` instead of running:

```powershell
curl.exe -s https://chain-of-command-sandy.vercel.app/healthz
```

**macOS / Linux:**

```bash
curl -s https://chain-of-command-sandy.vercel.app/healthz
```

Expected:

```json
{"ok":true}
```

If that fails, the deployment is down. See [Troubleshooting](#7-troubleshooting).

---

## 2. What to point at, and what to say

The page has four things worth pointing at. In order:

### The badge, top right

> **"No key needed."**

**Say:** *"The submission rules say the endpoint must open with no login, no key
and no token. That badge is not a claim, it's the config — there is no auth
layer in the code."*

### The question box

Click one of the four suggestion cards, or type your own. Good questions:

- `What is a Bloom filter and what is it used for?`
- `What is a write-ahead log and why does it matter after a crash?`
- `Compare Bloom filters and cuckoo filters for a cache layer.`

**Say:** *"One question in. It plans, builds a team for that specific question,
and runs the workers in parallel."*

### The answer

The answer arrives in about half a second. Point at the superscript numbers.

**Say:** *"Every one of those numbers is a stored source. Nothing in this
paragraph is asserted without one."*

### The two disclosures

Under the answer there are two collapsed rows: **Claims and evidence** and
**The team and this run**.

**Say:** *"This is the part that matters. Open the first one."*

---

## 3. The 3-minute demo — the evidence

### Step 1 — open "Claims and evidence"

You see each claim with:

- a green `ACCEPTED` tag
- the claim text
- the source URL
- **the exact excerpt that supports it**

**Say:** *"The claim and the passage it came from are stored together. A reviewer
can check this without leaving the page. And a URL on its own is never accepted
as evidence — the data model refuses to build a passage with an empty excerpt, so
a citation that looks valid cannot exist."*

### Step 2 — open "The team and this run"

You see:

- which agents were created, and how many claims each one owned
- four numbers: agents, tool calls, claims accepted, wall clock

Real values from a live run:

```
agents          2
tool calls      4
claims accepted 2/2
wall clock      0.47s
```

**Say:** *"Two agents, four tool calls, two claims, both accepted, under half a
second. And the trace names which agent owned which claim — that's the thing a
single agent cannot give you."*

### Step 3 — show the theme and text size

Bottom left of the sidebar:

- **Theme:** Light / Dark
- **Text size:** A− / A / A+ / A++

Click Dark. Click A++.

**Say:** *"Both are remembered. A judge who needs larger text can have it."*

This is a small thing, but it is the difference between a demo and a product.

### Step 4 — ask a second question

Type a different question without reloading. The first answer stays in the
thread, and the new question appears in **Recent** on the left.

**Say:** *"It keeps the thread. Each question gets its own team."*

---

## 4. The MCP demo — for a technical judge

Only do this if someone asks *"but is it really an MCP server?"* The submission
rules require one, so have the answer ready.

### The config file

The portal asks for an MCP config file. It is served live, generated from the
host that served it:

```
https://chain-of-command-sandy.vercel.app/mcp-config.json
```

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

**Say:** *"That's the file. Paste it into Claude Desktop or VS Code and the tools
appear. No key, no token."*

### It works with any client

The endpoint is not tuned to one provider. Verified against the behaviours each
client actually uses:

| Client | What it sends | Result |
|---|---|---|
| **ChatGPT** connector | `Origin: https://chatgpt.com` + CORS preflight | 200 |
| **Claude Desktop** | `Accept: text/event-stream` | 200, streams |
| **DeepSeek / OpenAI-compatible** | `Accept: application/json` only | 200, JSON |
| **VS Code / Cline / Cursor** | both types, no session id | 200, 19 tools |
| **MCP Inspector** | both types, session id | 200 |

Protocol versions `2024-11-05`, `2025-03-26`, `2025-06-18` and `2025-11-25` all
negotiate. The server is stateless, so no session id is required.

Run the check yourself:

```bash
python scripts/probe_clients.py
# 16/16 client behaviours passed
```

**Say:** *"It works with ChatGPT, Claude, DeepSeek and anything else that speaks
MCP. That's sixteen client behaviours, all passing."*

### Path A — the Inspector web UI, using the config file

This is the path to show if a judge wants to see the tools in a GUI. It takes
about 20 seconds because the config file does the typing for you.

**Step 1.** Download the config:

```
https://chain-of-command-sandy.vercel.app/mcp-config.json
```

It contains:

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

**Step 2.** Start the Inspector:

```bash
npx @modelcontextprotocol/inspector
```

It prints a URL like `http://localhost:6274` and opens it. You land on a
**Servers** dashboard.

**Step 3.** Click **Add Servers** (top right), then **Import from client config**.

**Step 4.** Under **From file**, upload the `mcp-config.json` you downloaded.

It reads the file and shows:

```
New servers (1)
  chain-of-command
```

**Step 5.** Click **Import 1 server**, then **Done**.

> **If you have imported it before**, the dialog says **Already exists (1)**
> instead, with **Overwrite / Skip / Rename**. Click **Overwrite**, then
> **Import 1 server**.

**Step 6.** Flip the switch on the `chain-of-command` card.

The card turns green and shows:

```
chain-of-command          ● Connected
HTTP  Streamable HTTP     MCP 2025-11-25
https://chain-of-command-sandy.vercel.app/mcp
```

The message log on the right records `TOOLS/LIST → OK`. Click the **Tools** tab
and all 19 tools are listed, including the five the brief names.

**Say:** *"That's the official MCP Inspector. I imported the config file the
portal asks for, and it connected with no URL typed and no credential."*

> **Why the config file matters here:** without it you would have to click
> **Add manually**, pick `Streamable HTTP`, and paste the URL by hand. The config
> file removes every one of those steps, which is exactly why the portal asks
> for it.

### Path B — the Inspector in CLI mode

If you want the tool list as text, with no clicking at all:

```bash
npx @modelcontextprotocol/inspector --cli \
  --transport http \
  --server-url https://chain-of-command-sandy.vercel.app/mcp \
  --method tools/list
```

You get the full tool list as JSON. Verified output includes `run_task`,
`get_task_status`, `get_task_result`, `get_task_trace`, `run_single_agent`.

**Say:** *"Same server, same 19 tools, one command."*

### Path C — a Python client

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
            print("tools:", len(tools.tools))          # 19

            res = await s.call_tool("run_task", {"prompt": "What is a Bloom filter?"})
            tid = json.loads(res.content[0].text)["task_id"]

            out = await s.call_tool("get_task_result", {"task_id": tid})
            d = json.loads(out.content[0].text)
            print("status:", d["status"], "| claims:", len(d["claims"]))

asyncio.run(main())
```

Real output:

```
tools: 19
status: completed | claims: 2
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

## 5. The local demo — if you want to show the code

Only if the room wants to see it running from source.

### Install

```bash
cd chain_of_command
pip install -r requirements.txt
```

### See the profiles

```bash
python -m coc.cli profiles
```

```
name         provider             model                                          key
--------------------------------------------------------------------------------------------
keyless      keyless              tool-grounded (no model key required)          n/a
mock         mock                 deterministic-mock                             n/a
replay       replay               recorded: nvidia/nemotron-3-ultra-550b-a55b:fr  n/a
small        openai-compatible    nvidia/nemotron-3-ultra-550b-a55b:free         yes
strong       openai-compatible    openrouter/free                                yes
```

**Say:** *"`keyless` is the default and needs no key. The model-backed profiles
exist and are wired, but the thing a judge calls is retrieval plus verification."*

### Run one task

```bash
python -m coc.cli run "What is a write-ahead log and why does it matter after a crash?"
```

Real output:

```
run_id      : run_2ed8ab33ad08
status      : completed
profile     : keyless
agents      : 2
tool calls  : 10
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

### Run the tests

```bash
python -m pytest
```

```
145 passed in 9.21s
```

**Say:** *"145 tests. Several of them exist because deploying found bugs the
tests didn't."*

### Run the submission validator

```bash
python scripts/validate_submission.py https://chain-of-command-sandy.vercel.app
```

```
47/47 checks passed
All checks passed.
```

**Say:** *"That's the judges' own rules, checked against the live URL."*

---

## 6. Cross-questions

The questions you will actually get, and how to answer without bluffing.

### "Isn't this just a wrapper around ChatGPT?"

No. There is no model in the default path at all. The `keyless` profile answers
from real retrieved sources — it calls a lookup tool and a paper-search tool, and
composes the answer from what came back. That is why it needs no API key.

### "What stops it making things up?"

A claim is only accepted if the evidence it points at exists in the registry and
carries a real quoted excerpt. A URL on its own is never accepted. If a claim
fails, it goes back to the agent that wrote it; if it still fails, it is listed
as unresolved rather than asserted.

### "How is this different from one agent?"

That is the exact question the brief asks, so we built the harness to answer it:
same prompt, same profile, same tools, and a blind A/B grading sheet with the
mapping in a separate key file.

**Be honest:** the harness exists, but the human scores are the missing input. We
have not published a paired result that favours the team. Say that plainly.

### "Does it scale? What breaks first?"

Cost and latency, in that order. Every extra agent is more model calls. The
keyless profile sidesteps cost by not using a model, but a real deployment with
model-backed profiles would need per-run budgets.

### "What did you not finish?"

- The grading harness needs human scores before it produces a paired result.
- Contradiction detection is shallow — a shared subject with a disagreeing
  number, not semantic entailment.
- The keyless profile is retrieval-based, not reasoning-based. It answers factual
  questions well and open-ended judgement questions poorly.

### "Who did what on the team?"

Have this ready and be specific. Three people, and each should be able to name
their own part without hesitating.

### If you get a question you cannot answer

1. **"I don't know."** Then stop. Do not fill the silence.
2. **"Here's how we'd find out."** Name the measurement.
3. **"Can I show you the part I do know?"** Redirect to something real.

Never invent a number. Every figure in this document was measured, and a judge
who checks will find them correct.

---

## 7. Troubleshooting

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

### The page loads but the answer never appears

Open the browser console. If you see a 504, the run exceeded the 90-second cap.
Try a simpler factual question.

### The answer says "No claim survived review"

The retrieval found nothing relevant for that prompt. Use a factual question with
a well-known subject:

- ✅ "What is a Bloom filter?"
- ✅ "What is a write-ahead log?"
- ❌ "Write me a poem about databases" (not a factual question)

### `421 Invalid Host header`

The MCP SDK rejects a Host header it does not recognise. The deployment sets
`COC_ALLOWED_HOSTS` to allow its own domain. If you move to a new host, add that
host to the variable.

### `run_task` returns `pending` and never finishes

On a serverless host the process freezes after the response, so a background task
is killed. The deployment sets `COC_INLINE_RUNS=1`, which awaits the run inside
the request. If you deploy elsewhere, set it too.

### `ModuleNotFoundError: No module named 'coc'`

Run from the project root, or set the path:

```bash
cd chain_of_command
export PYTHONPATH=$(pwd)     # Windows: $env:PYTHONPATH = (Get-Location).Path
```

---

## 8. Command reference

### The page

| URL | What it is |
|---|---|
| `/` | The chat interface |
| `/healthz` | `{"ok":true}` |
| `/mcp` | The MCP endpoint (Streamable HTTP) |
| `/mcp-config.json` | The config a client needs, generated from the host |
| `/api/run` | `POST {"prompt": "..."}` → the run as JSON |

### CLI

| Command | What it does |
|---|---|
| `python -m coc.cli profiles` | List model profiles and whether each needs a key |
| `python -m coc.cli run "<prompt>"` | Run the team on one prompt |
| `python -m coc.cli compare "<prompt>"` | Team vs single-agent baseline |
| `python -m coc.cli bench` | Cross-domain benchmark |
| `python -m coc.cli grade <run_id>` | Emit a blind A/B grading sheet |
| `python -m coc.cli dashboard` | Render the run store to HTML |
| `python -m coc.cli serve --transport streamable-http` | Start the MCP server locally |

### Scripts

| Command | What it does |
|---|---|
| `python -m pytest` | 145 tests |
| `python scripts/validate_submission.py <url>` | 47 submission checks against a live URL |

### Environment variables

| Variable | Default | What it does |
|---|---|---|
| `COC_PROFILE` | `keyless` | Which model profile to use |
| `COC_DB` | `coc_runs.db` | Where runs are stored |
| `COC_TRANSPORT` | `stdio` | `stdio`, `sse`, or `streamable-http` |
| `COC_STATELESS_HTTP` | `1` | No session between requests (serverless) |
| `COC_INLINE_RUNS` | `0` | Await the run inside the request (serverless) |
| `COC_ALLOWED_HOSTS` | *(empty)* | Comma-separated Host allowlist |
| `COC_DEMO_TIMEOUT` | `90` | Seconds before the demo page gives up |
| `OPENROUTER_API_KEY` | *(unset)* | Only needed for the `small`/`strong` profiles |

---

## The one thing to remember

Open the URL. Type a question. Point at the citations.

```
https://chain-of-command-sandy.vercel.app
```

If that loads, you can demo it. Everything else is detail.
