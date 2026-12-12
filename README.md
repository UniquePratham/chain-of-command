<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo/logo-lockup-dark.png">
    <img src="assets/logo/logo-lockup.png" alt="Chain of Command" width="420">
  </picture>
</p>

<p align="center">
  <a href="https://chain-of-command-sandy.vercel.app"><img alt="Live demo" src="https://img.shields.io/badge/live-demo-1A6B58"></a>
  <a href="https://chain-of-command-sandy.vercel.app/mcp"><img alt="MCP endpoint" src="https://img.shields.io/badge/MCP-no%20key%20needed-1A6B58"></a>
  <img alt="Tests" src="https://img.shields.io/badge/tests-156%20passing-1A6B58">
  <img alt="Tools" src="https://img.shields.io/badge/MCP%20tools-19-1A6B58">
  <img alt="Python" src="https://img.shields.io/badge/python-3.12-1A6B58">
</p>

<p align="center">
  <strong>Selected as one of 34 teams from 800+ abstracts</strong><br>
  SEED Hackathon 2026 · Brief 02: Multi-Agent Systems
</p>

---

A self-assembling team of agents that answers one question and shows what every
sentence rests on. Every material claim in the answer is either backed by a
stored source you can open, or explicitly labelled unresolved. Nothing is
asserted without support.

**Try it:** [chain-of-command-sandy.vercel.app](https://chain-of-command-sandy.vercel.app)
— type a question, get an answer with a citation behind every sentence. No
login, no key, no token.

<p align="center">
  <img src="artifacts/shots/readme-light.png" alt="The Chain of Command chat page in light theme, with a question box and four suggested questions" width="880">
</p>

<p align="center">
  <img src="artifacts/shots/readme-evidence.png" alt="The same page in dark theme after a run, showing two accepted claims each with its DOI source and the stored excerpt that supports it" width="880">
</p>

---

## Contents

- [Why this exists](#why-this-exists)
- [How it works](#how-it-works)
- [What makes it different](#what-makes-it-different)
- [Use it](#use-it)
- [The MCP endpoint](#the-mcp-endpoint)
- [Measured results](#measured-results)
- [Architecture](#architecture)
- [Development](#development)
- [Project layout](#project-layout)
- [Limitations](#limitations)
- [Credits](#credits)

---

## Why this exists

Ask an AI a hard question and you get a confident answer. Some of it is real,
some of it is invented, and **nothing in the output marks which is which**. That
is the dangerous failure, because it is invisible.

Chain of Command fixes that by making evidence a precondition for assertion. A
claim that cannot be traced to a retrieved passage does not reach the answer. It
is either sent back to the agent that wrote it, or listed as unresolved.

## How it works

One prompt in, one reviewed answer out.

```
prompt
  │
  ├─ planner ────────► dependency graph of subtasks
  │
  ├─ agent factory ──► a specialist per subtask, created at run time
  │
  ├─ workers ────────► run concurrently, call allowlisted tools,
  │                    message each other directly
  │
  ├─ reviewers ──────► reject a specific claim, send it back to its author
  │
  └─ synthesis ──────► accepted claims only, plus what could not be supported
```

There is no roster of topic agents in the codebase. The roles come from the
prompt, which is why the same system handles a database question and a history
question without a new agent being written.

## What makes it different

**A claim is accepted only with its evidence.** The claim and the passage it
came from are stored together. A URL on its own is never evidence — the data
model refuses to build a passage with an empty excerpt, so a citation that looks
valid cannot exist.

**A failure is repaired, not hidden.** When a reviewer rejects a claim, only that
claim goes back to the agent that wrote it. The rest of the work survives.

**It refuses rather than guesses.** A question about the present moment, the
speaker's own data, or a subject that does not exist gets no answer. Retrieval
would return an article about the *word* and the answer would be confidently
wrong, which is worse than saying nothing.

**It works with any MCP client.** ChatGPT, Claude Desktop, DeepSeek and other
OpenAI-compatible clients, VS Code, Cline, Cursor, and the MCP Inspector. Each
gets the response format it asked for.

## Use it

### The page

Open [chain-of-command-sandy.vercel.app](https://chain-of-command-sandy.vercel.app)
and type a question. Light and dark themes, four text sizes, and the evidence one
click from the answer.

### The CLI

```bash
pip install -r requirements.txt

python -m coc.cli profiles          # which model profiles exist, and which need a key
python -m coc.cli run "What is a Bloom filter?"
python -m coc.cli compare "What is a Bloom filter?"   # team vs one agent
python -m coc.cli dashboard         # render the run store to HTML
```

### The MCP endpoint

```bash
# macOS / Linux / Git Bash
curl -s https://chain-of-command-sandy.vercel.app/healthz
# {"ok":true}
```

```powershell
# Windows PowerShell: `curl` is an alias for Invoke-WebRequest, so use curl.exe
curl.exe -s https://chain-of-command-sandy.vercel.app/healthz
```

## The MCP endpoint

**Live:** `https://chain-of-command-sandy.vercel.app/mcp`

No login, no key, no token. The default profile is `keyless`, which answers from
real retrieved sources with no model credential.

### Connect a client

The config is served live, generated from the host that served it:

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

Paste it into Claude Desktop, VS Code, or any MCP client. The tools appear with
no credential.

### Tools

**Start here.** `ask` returns the finished answer, its claims, the evidence
behind each claim, and the team — in one call. A client that calls one tool and
stops still gets something usable.

| Tool | Purpose |
|---|---|
| `ask(prompt, profile, ...)` | **One call: answer, claims, evidence, team** |
| `run_task(prompt, profile, ...)` | Same payload. The brief's tool name. |
| `get_task_status(task_id)` | Poll stage, progress, errors |
| `get_task_result(task_id)` | Answer, claims, evidence, metrics |
| `get_task_trace(task_id)` | Which agent did what, and every review issue |
| `run_single_agent(prompt)` | The single-agent baseline to compare against |
| `get_task_evidence(task_id, claim_id)` | Evidence behind a claim |
| `compare_with_baseline(task_id)` | Paired team-vs-baseline comparison |
| `cancel_task(task_id)` | Cancel a running task |
| `reset_demo_data()` | Clear stored tasks between tests |
| `list_tasks(limit)` | Recent tasks |
| `health()` | Liveness check |
| `list_model_profiles()` | Configured models. Never returns keys. |
| `list_tools_available()` | The allowlisted tool surface |

Aliases (`run_team_task`, `get_run_status`, `get_run_report`, `get_run_evidence`,
`cancel_run`) are kept for the earlier names. **19 tools in total.**

### Verified client behaviours

| Client | What it sends | Result |
|---|---|---|
| ChatGPT connector | `Origin: https://chatgpt.com` + CORS preflight | 200 |
| Claude Desktop | `Accept: text/event-stream` | 200, streams |
| DeepSeek / OpenAI-compatible | `Accept: application/json` only | 200, JSON |
| VS Code / Cline / Cursor | both types, no session id | 200, 19 tools |
| MCP Inspector | both types, session id | 200 |

Protocol versions `2024-11-05`, `2025-03-26`, `2025-06-18` and `2025-11-25` all
negotiate. The server is stateless, so no session id is required.

## Measured results

Every number below was produced by a script in this repository, against the live
endpoint.

### The tool's value, measured

Twenty prompts through both paths:

| | team | single agent |
|---|---|---|
| claims asserted | 21 | 90 |
| **with a source** | **21** | **0** |
| **source rate** | **100%** | **0%** |
| answers with a citation | 11 | 0 |
| **refused when it should** (9 prompts) | **9/9** | **3/9** |

The single agent asserts four times as much and sources none of it. It also
answers six of the nine questions it should have refused.

```bash
python scripts/measure_value.py
```

### Quality gates

| Gate | Command | Result |
|---|---|---|
| Unit tests | `python -m pytest` | **156 passed** |
| Submission rules | `python scripts/validate_submission.py <url>` | **47/47** |
| Client behaviours | `python scripts/probe_clients.py` | **16/16** |
| Edge cases | `python scripts/probe_edge_cases.py` | **23/23** |

The edge cases cover stable facts, multi-question prompts, live data, private
data, adversarial input, and malformed input. Each declares what a correct answer
must do, so a confidently wrong answer fails rather than passing silently.

## Architecture

```
coc/
  models.py      Pydantic models: Claim, Evidence, Review, RunResult, AgentSpec
  bus.py         any-to-any message bus with identity and budget checks
  registry.py    evidence and claim registries; validation, contradiction search
  planner.py     prompt → task graph; agent factory
  runtime.py     plan → team → workers → review → revise → synthesise
  tools.py       allowlisted tools, AST calculator sandbox, injection scan
  keyless.py     answers from real retrieval with no model credential
  profiles.py    model profile registry
  providers.py   mock and OpenAI-compatible providers
  server.py      19 MCP tools
  http_app.py    ASGI app: /mcp, /, /api/run, /mcp-config.json, /logo/*
  web.py         the demo page and its JSON API
  store.py       SQLite run store
  dashboard.py   read-only HTML renderer
  cli.py         run, compare, bench, grade, dashboard, profiles, serve
```

**Stack:** Python 3.12 · MCP SDK (`MCPServer`, Streamable HTTP) · Starlette ·
Pydantic · SQLite · pytest · Playwright (screenshots and video) · Vercel
(serverless) · Docker.

**Retrieval:** DuckDuckGo Instant Answer for encyclopedic background, OpenAlex
for scholarly sources. Both keyless.

## Development

```bash
pip install -r requirements.txt

python -m pytest                                       # 156 tests
python -m coc.cli serve --transport streamable-http    # local MCP server
python scripts/validate_submission.py http://localhost:8000/mcp
```

### Deploy

```bash
npx vercel deploy --prod --yes
# or
docker run -p 8080:8080 -e PORT=8080 uniquepratham/chain-of-command:latest
```

See [docs/DEPLOY.md](docs/DEPLOY.md) for Render, Fly, Docker and Vercel.

### Environment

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

## Project layout

```
coc/                 the package
tests/               156 tests
scripts/             validation, probes, measurement, deck and video renderers
slides/              deck source (outline.json) and the built deck
assets/logo/         the mark, lockups, favicons
artifacts/           built deck, video, screenshots, dashboard, facts
docs/                architecture, evaluation, deploy, demo guide, pitch
api/                 Vercel entry point
```

## Limitations

Stated plainly, because a reviewer will ask.

- **The keyless profile is not a model.** It answers from retrieved sources and
  says when it found nothing. It will not match a frontier model on open
  reasoning.
- **Contradiction detection is shallow.** It flags a shared subject with a
  disagreeing number, not semantic entailment.
- **The blind A/B harness needs human scores.** The harness exists; the scores
  are the missing input.
- **Retrieval is two keyless sources.** A production deployment would add a
  paid search API and a reranker.

## Credits

Built by **Team #29 Utopians** — Pratham Agarwal, Gaurab Samadder, Santanu Shaw
— for SEED Hackathon 2026, Brief 02: Multi-Agent Systems.

Selected as one of 34 teams from 800+ abstracts.

The deck was built with [pptxgenjs](https://gitbrent.github.io/PptxGenJS/) through
a presentation skill; the logo was generated with Vultr `z-image-turbo`.

## Licence

MIT. See [LICENSE](LICENSE).
