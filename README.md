<p align="center">
  <img src="assets/logo/logo-lockup.png" alt="Chain of Command" width="420">
</p>

<p align="center">
  <a href="https://chain-of-command-sandy.vercel.app"><img alt="Live demo" src="https://img.shields.io/badge/live-demo-1A6B58"></a>
  <a href="https://chain-of-command-sandy.vercel.app/mcp"><img alt="MCP endpoint" src="https://img.shields.io/badge/MCP-no%20key%20needed-1A6B58"></a>
  <img alt="Tests" src="https://img.shields.io/badge/tests-148%20passing-1A6B58">
  <img alt="Tools" src="https://img.shields.io/badge/MCP%20tools-19-1A6B58">
</p>

A self-assembling team of agents that answers one prompt and shows what each
claim rests on. Built for SEED Hackathon 2026, Brief 02: Multi-Agent Systems.

**Try it now:** [chain-of-command-sandy.vercel.app](https://chain-of-command-sandy.vercel.app)
— type a question, get an answer with a source behind every sentence. No login,
no key.

**Submission status:** see [SUBMISSION.md](SUBMISSION.md) for the four required
items and exactly what remains. Validate at any time with:

```bash
python scripts/validate_submission.py
```

The system is not a chat demo. Its differentiator is that every material claim
in the final answer is either backed by stored evidence or explicitly labelled
unresolved. Reviewers reject a specific claim and send it back to the agent that
wrote it.

## Public MCP endpoint

**Live:** `https://chain-of-command-sandy.vercel.app/mcp`

The endpoint the judges connect to needs **no login, no key and no token**. The
default profile is `keyless`, which answers arbitrary prompts from real retrieved
sources.

```bash
# what a judge does (macOS / Linux / Git Bash)
curl -s https://chain-of-command-sandy.vercel.app/healthz
# {"ok":true}
```

```powershell
# Windows PowerShell: `curl` is an alias for Invoke-WebRequest, so use curl.exe
curl.exe -s https://chain-of-command-sandy.vercel.app/healthz
# {"ok":true}
```

The image is also published, so you can run it without building:

```bash
docker run -p 8080:8080 -e PORT=8080 uniquepratham/chain-of-command:latest
```

Then the endpoint is `http://localhost:8080/mcp`. For other hosts see
[docs/DEPLOY.md](docs/DEPLOY.md) — Render, Fly, Docker or Vercel, all configured.

Verify a deployed endpoint the way a judge will:

```bash
python scripts/validate_submission.py https://chain-of-command-sandy.vercel.app
# 47/47 checks passed
```

## What it does

1. A **planner** turns one prompt into a dependency graph of subtasks.
2. An **agent factory** creates specialists for those subtasks at run time from
   generic capabilities. There is no roster of topic agents in the code.
3. **Workers** run concurrently, call allowlisted tools, and can message any
   other agent in the run, directly or by broadcast.
4. **Reviewers** check evidence support, traceability of numbers, and
   contradictions, then return targeted feedback to the responsible agent.
5. **Synthesis** builds the answer from accepted claims only, strips citations
   that point at no accepted claim, and lists anything unresolved.
6. The whole team is exposed as an **MCP server**, so any assistant can submit a
   task and read back the evidence.

## Install

```bash
cd chain_of_command
pip install -r requirements.txt
```

Python 3.11 or newer.

## Run it

No key and no network are needed. The default profile replays recorded
real-model output.

```bash
python -m coc.cli profiles
python -m coc.cli run "Explain how a write-ahead log keeps a database consistent after a crash."
```

```bash
python -m coc.cli compare "Explain how a write-ahead log keeps a database consistent after a crash."
python -m coc.cli dashboard
```

Open `artifacts/dashboard/index.html`.

## Model profiles

A profile is a named bundle of provider settings resolved **server-side** from
the environment. A caller passes a profile *name*, never a key.

| Profile | What it is | Needs a key |
|---|---|---|
| `keyless` | Answers from real retrieved sources. **The default.** | no |
| `mock` | Deterministic, not a language model. Exercises the machinery. | no |
| `replay` | Recorded real-model output, replayed verbatim. | no |
| `small` | Live OpenRouter free-tier model. | yes |
| `strong` | Live OpenRouter free-tier model. | yes |

```bash
python -m coc.cli profiles
```

```bash
python -m coc.cli run "your prompt" --profile small
```

Configure profiles in `.env` (see `.env.example`):

```
COC_PROFILES='{
  "small": {"provider":"openai-compatible","base_url":"https://openrouter.ai/api/v1",
            "model":"nvidia/nemotron-3-ultra-550b-a55b:free",
            "api_key_env":"OPENROUTER_API_KEY","max_tokens":700}
}'
OPENROUTER_API_KEY=...
```

Keys are read from the environment only. They are never written to the run
store, never returned by a tool, and are scrubbed from errors by
`providers.redact`.

## Connect an external assistant

```bash
python -m coc.cli serve --transport stdio
```

```json
{
  "mcpServers": {
    "chain-of-command": {
      "command": "python",
      "args": ["-m", "coc.cli", "serve", "--transport", "stdio"],
      "cwd": "C:/path/to/chain_of_command"
    }
  }
}
```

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

## Tools workers may call

| Tool | Source | Notes |
|---|---|---|
| `lookup` | DuckDuckGo Instant Answer | Encyclopedic abstract plus canonical URL |
| `search_papers` | OpenAlex | Titles, years, DOIs, abstracts |
| `fetch_url` | any http/https | Size-capped, content-type checked |
| `calculator` | local | AST sandbox, arithmetic only |

Wikimedia blocks this network outright (robot policy), so the encyclopedic
lookup goes through DuckDuckGo, which returns the same kind of abstract.

## Safety

- **Tool allowlist.** No shell, no filesystem, no arbitrary network effects.
- **Calculator sandbox.** AST walk with an operator and function allowlist.
  `__import__`, attribute access, lambdas and comprehensions are rejected.
- **URL policy.** http/https only, 200 kB cap, content-type allowlist, 3 redirects.
- **Prompt injection.** Retrieved text is scanned for instruction-like content.
  It is passed to the model as data, and the run counts the attempt.
- **Bounded runs.** Workers, review rounds, messages, wall clock and model calls
  are all capped. When a bound is hit the run reports what it could not resolve.
- **Graceful degradation.** A provider failure in one stage degrades that stage
  instead of destroying the run.

## Tests

```bash
python -m pytest
```

119 tests, including one that starts the server as a separate process and drives
it with the official MCP client.

## Layout

```
coc/
  models.py       typed messages, claims, evidence, run results
  bus.py          any-to-any message bus with identity and budget checks
  registry.py     evidence and claim registries, validation, contradiction check
  planner.py      task graph planning and dynamic agent creation
  runtime.py      the orchestration loop
  tools.py        allowlisted tools, calculator sandbox, injection scan
  profiles.py     named model profiles resolved server-side
  providers.py    mock and OpenAI-compatible adapters, retry, redaction
  replay.py       recorded-response provider
  baseline.py     single-agent baseline and paired comparison
  grading.py      blind A/B rubric grading
  server.py       MCP server
  store.py        SQLite run store
  dashboard.py    read-only HTML view
  cli.py          command line entry point
fixtures/         recorded real-model responses
tests/            119 tests
docs/             architecture, evaluation, demo script
```

## Known limitations

- The `mock` profile is not a language model. Numbers from a mock run say
  nothing about model quality.
- The `replay` profile serves recorded output. It proves the pipeline and shows
  genuine model text, but it cannot answer a prompt that was not recorded.
- The contradiction check is conservative: it compares claims that share a
  subject phrase and disagree on a number. It is not semantic entailment.
- The run store is SQLite. The interface is narrow enough to swap for Postgres,
  but that swap has not been written.
- The baseline produces no claim or evidence records, so evidence coverage is
  not comparable between the two arms. Quality needs blind rubric scoring.
- Free-tier models rate-limit aggressively. A live demo should use `replay` and
  keep a live profile as a bonus.
