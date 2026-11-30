# Architecture

## Components

```
                    external assistant (any MCP client)
                                 |
                                 v
                        +------------------+
                        |   MCP server     |  server.py
                        |  run_team_task   |
                        |  get_run_report  |
                        |  get_run_evidence|
                        +--------+---------+
                                 |
                                 v
   +-------------------------------------------------------------+
   |                        TeamRuntime                          |
   |                                                             |
   |  Planner ---> AgentFactory ---> Scheduler ---> MessageBus   |
   |     |              |                |              |         |
   |     v              v                v              v         |
   |  TaskGraph     AgentSpec[]      workers        any-to-any    |
   |                                    |                        |
   |                                    v                        |
   |                              ToolBox (allowlist)            |
   |                                                             |
   |  EvidenceRegistry <---- workers + tools                     |
   |  ClaimRegistry    <---- workers                             |
   |                                                             |
   |  Reviewer ---> RevisionController ---> Synthesis            |
   +-------------------------------------------------------------+
                                 |
                                 v
                            RunStore (SQLite)
                                 |
                                 v
                        dashboard.py (read-only HTML)
```

## Data flow for one run

1. `run_team_task` validates the prompt and limits, resolves the model profile
   server-side, creates a run id, and starts the runtime as a background task.
2. The planner asks the model for a JSON task graph. The graph is validated into
   `TaskGraph`; a malformed plan raises rather than being guessed at.
3. The factory creates one `AgentSpec` per subtask. The system prompt is written
   from the subtask's capability and the run's constraints.
4. The scheduler repeatedly selects subtasks whose dependencies are satisfied and
   runs them concurrently under a semaphore.
5. Each worker may call allowlisted tools. Every tool result becomes an
   `Evidence` record with a stored excerpt, and the evidence id is handed back to
   the model so a claim can cite it.
6. Worker output is parsed into claims. Evidence is registered first, then each
   claim's evidence ids are **remapped** onto the ids that survived dedupe.
7. Review runs deterministic checks first (missing evidence, dangling ids,
   untraceable numbers, contradictions), then a model reviewer.
8. Flagged claims go back to the agent that wrote them. The agent repairs only
   that claim. The claim is re-validated.
9. Synthesis uses accepted claims only. Citation markers that point at no
   accepted claim are stripped. Unresolved claims are listed separately.

## Message protocol

`AgentMessage` carries `message_id`, `run_id`, `sender_agent_id`,
`recipient_agent_id` (or `*`), `message_type`, `payload`, `evidence_refs`,
`parent_message_id`, `correlation_id`, `created_at` and `status`.

The bus enforces three invariants and nothing else:

- the sender must be registered in this run (no impersonation),
- the recipient must be registered, or be the broadcast target,
- the run must be under its message budget.

It does not impose a manager-worker topology. `direct_pairs()` exists so a test
can assert that two non-lead agents actually talked to each other.

## Trust boundaries

| Boundary | Control |
|---|---|
| MCP input | Pydantic validation, range limits on every argument |
| Model profile | Name only; key resolved server-side from env |
| Retrieved text | Treated as data; scanned for instruction-like content |
| Model output | Parsed into typed records; unparseable output yields no claims |
| Citations | Markers beyond the accepted-claim count are stripped |
| Credentials | Environment only; scrubbed from errors by `redact()` |
| Run isolation | Messages carry `run_id`; cross-run sends are rejected |
| Tool surface | Explicit allowlist; no shell, no filesystem |

## Why the claim registry is the core

A multi-agent system that produces fluent prose is easy. The hard part is
knowing which sentences are supported. Every claim record stores its type
(sourced fact, calculation, inference, assumption, recommendation), the evidence
ids behind it, and a status. `ClaimRegistry.validate` refuses to accept a claim
whose evidence does not exist, whose passage has no stored excerpt, whose
calculation has no formula, or whose numbers appear in none of its evidence.

That is why a URL alone is never evidence: `Evidence` refuses to construct a
retrieved passage with an empty excerpt.

## Two bugs this design caught during the build

Both were found by looking at a rendered run, not by reading the code.

1. **Evidence ids were merged away.** Dedupe returned an existing record, but
   claims still pointed at the discarded new id, so every claim failed with
   `invalid_citation`. Fixed by remapping claim evidence ids through an
   `old_id -> stored_id` map.
2. **Synthesis invented citations.** With one accepted claim, the model wrote
   `[1]` through `[5]`. The answer looked better sourced than it was. Fixed by
   stripping any marker beyond the accepted-claim count.

## Bounds

`RunLimits` caps workers, review rounds, messages, wall-clock seconds and model
calls. When a bound is hit the run stops and reports what it could not resolve.
It does not fill the gap.

## Provider resilience

`OpenAICompatibleProvider` always sends `max_tokens`. OpenRouter reserves credit
against the model's full context window when the field is absent, which fails
with 402 on a low-balance key even for a short reply. Transient failures (429,
5xx, timeouts) are retried with exponential backoff; 402 is not retried because
waiting cannot fix it.

A provider failure inside one stage degrades that stage rather than destroying
the run: the worker returns no claims, the reviewer returns no issues, and
synthesis falls back to listing the accepted claims.
