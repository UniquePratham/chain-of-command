# Mentor call — agenda

**Mentor:** Ngoc Phan — MS Computer Science, George Washington University; Dell Technologies, Austin.
**Session:** Thu 3 Dec 2026, 2:30–3:00 pm EST (Fri 4 Dec, 1:00–1:30 am IST). 30 minutes.
**Team:** #29 Utopians — Pratham Agarwal, Gaurab Samadder, Santanu Shaw.
**Project:** Chain of Command.

## Agenda text (990 characters — paste into the form)

```
Team #29 Utopians - Chain of Command.

What we built: a self-assembling agent team behind one MCP endpoint. A planner splits a question into roles, workers run concurrently, and every claim must cite a retrieved source before it reaches the answer. Claims that fail review get repaired, not dropped.

Status: 156 tests, 19 MCP tools, public keyless endpoint, Docker image.

What we want in 30 minutes:

1. Evaluation. We grade blind A/B on 4 weighted dimensions, but a human fills the sheet and our benchmark is 5 prompts. What is the smallest honest eval that survives judging?

2. Our keyless profile answers from live tool results, not an LLM, so judges can call it with no key. Honest framing, or does it undercut the demo?

3. Contradiction detection is shallow - same subject, conflicting values. Where is the line between good enough and overclaiming?

4. Dell lens: if this ran for a real team, what breaks first - cost, latency, or trust?

We'll bring the endpoint and a 90s trace.
```

## Why these four questions

The mentor is a working engineer at Dell finishing an MS in CS. That combination is useful for two different things, and the agenda is built to use both:

- **Questions 1 and 3 are research questions.** Evaluation design and the boundary between a defensible claim and an overclaim are exactly what a CS master's programme trains you to interrogate. These are the questions a judge will also ask, so getting them wrong is expensive.
- **Question 4 is an industry question.** Dell ships to enterprise teams. "What breaks first at scale" is a question only someone who has operated a system can answer, and it is the one we cannot answer from inside the project.
- **Question 2 is a disclosure, not a question.** We lead with the limitation rather than waiting to be caught by it. If the keyless profile is a problem, we want to hear it on 3 December, not on finale night.

## What to bring

1. The endpoint URL, already open in a browser tab, so the mentor can call a tool live.
2. The 90-second trace — `get_task_trace` on a completed run, showing a claim being rejected and repaired.
3. The grading sheet, so question 1 has something concrete to point at.

## Numbers in this agenda — all verified

| Claim | Verified by |
|---|---|
| 156 tests | `python -m pytest` → `156 passed in 13.75s` |
| 19 MCP tools | `build_server().list_tools()` → 19; matches `artifacts/facts.json` |
| 4 weighted rubric dimensions | `coc/grading.py` → `RUBRIC` weights 0.35 / 0.25 / 0.25 / 0.15 |
| Benchmark is 5 prompts | `artifacts/benchmark_results.json` → `len(runs) == 5` |
| Public keyless endpoint | `coc/keyless.py` + `profiles.json` default profile |
| Docker image | `uniquepratham/chain-of-command:latest` |

## After the call

The pack is explicit: booking and not attending counts the same as never booking. Attendance is a disqualification gate, not a nice-to-have.

Send a short thank-you within 24 hours that states what we changed as a result. That closes the loop and gives the mentor a reason to remember the team.
