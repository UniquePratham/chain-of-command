# Pitch deck outline

Nine slides. Every number here is measured from the running system, not
estimated. Re-run `python scripts/validate_submission.py` before you present so
the figures are current.

---

## Slide 1 — Title

**Chain of Command**
A self-assembling agent team that shows its evidence

SEED Hackathon 2026 · Brief 02 · Multi-Agent Systems

---

## Slide 2 — The failure

One agent on a large task:

- forgets a decision it made in paragraph one by paragraph four,
- contradicts itself between sections,
- fills the gap with a sentence that sounds exactly as certain as the sourced
  ones around it.

**Nothing in the output marks which parts were known and which were guessed.**

That last one is the dangerous failure, because it is invisible.

---

## Slide 3 — What we built

One prompt in, one reviewed answer out.

1. **Planner** — turns the prompt into a dependency graph.
2. **Agent factory** — creates specialists for those subtasks at run time.
   No roster of topic agents exists in the code.
3. **Workers** — run concurrently, call allowlisted tools, message each other
   directly.
4. **Reviewers** — reject a specific claim and send it back to the agent that
   wrote it.
5. **Synthesis** — uses accepted claims only, and lists what it could not
   support.

---

## Slide 4 — The part that matters

**Every material claim is either backed by stored evidence or labelled
unresolved.**

A claim is accepted only when:

- the evidence it points at exists in the registry,
- a retrieved passage carries its actual excerpt,
- a calculation carries its formula and inputs,
- every number in the claim appears in that evidence.

A URL on its own is never evidence. The model refuses to construct one.

---

## Slide 5 — Live proof

Show the dashboard (`artifacts/dashboard/index.html`).

Point at one claim:

- the claim text,
- the source (a DOI),
- the quoted excerpt that supports it.

Then show the review table: which claim was rejected, why, and which agent was
asked to fix it.

---

## Slide 6 — The comparison

The brief asks one question: on the same prompt and model, does the team beat a
single agent?

We built the harness to answer it honestly:

- same prompt, same model profile, same tools,
- blind A/B grading with the mapping in a separate key file,
- four weighted dimensions: correctness, completeness, support, calibration,
- cost reported either way, including when the team used more.

**We publish the paired numbers whether or not they favour the team.**

---

## Slide 7 — Safety

| Control | What it does |
|---|---|
| Tool allowlist | No shell, no filesystem, no arbitrary network |
| Calculator sandbox | AST walk; `__import__`, attribute access, lambdas rejected |
| URL policy | http/https only, 200 kB cap, content-type checked |
| Prompt injection | Retrieved text scanned; passed as data; attempt counted |
| Bounded runs | Workers, rounds, messages, wall clock, model calls all capped |
| Citation integrity | Markers beyond the accepted-claim count are stripped |

---

## Slide 8 — Numbers

Fill these from a fresh run:

```
agents created for one prompt : 3
claims extracted              : 3
claims accepted               : 3
claims unresolved             : 0
evidence records              : 3
model calls                   : 6
tool calls                    : 0 (keyless profile answers from lookup)
tests passing                 : 129
submission checks passing     : 47/47
```

State plainly which profile produced them. `keyless` answers from real retrieved
sources; `replay` serves recorded real-model output; `small`/`strong` call a live
model.

---

## Slide 9 — What is next

- Live model profiles are wired; they need a key and a paid tier for volume.
- Contradiction detection is conservative today; semantic entailment is the next
  step.
- The run store is SQLite; the interface is narrow enough for Postgres.
- The grading harness exists; the human scores are the missing input.

**Close on the one sentence:** a team of agents is worth its cost only when its
work can be checked.

---

## Three-minute demo video script

| Time | Shot |
|---|---|
| 0:00 | Title card, one sentence on the failure |
| 0:20 | Terminal: `python -m coc.cli profiles` — show `keyless` needs no key |
| 0:35 | Terminal: `python -m coc.cli run "What is a bloom filter?"` |
| 1:00 | Cut to the dashboard: claim, DOI, excerpt |
| 1:40 | Show the review table and one rejected claim |
| 2:10 | Terminal: `python -m coc.cli compare "..."` — show the cost ratio |
| 2:40 | MCP Inspector connected to the public URL, 18 tools listed |
| 2:55 | Close on the one sentence |

Record at 1080p. Keep the terminal font large enough to read on a laptop.
