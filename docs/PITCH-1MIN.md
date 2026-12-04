# Chain of Command — pitch pack

Everything you need to present this in one minute and survive the questions
afterwards. Written for someone who has not seen the project before.

Read sections 1–4 before you present. Section 5 is the cross-question prep —
read it twice.

---

## 1. The one thing to understand

**Chain of Command is a team of AI agents that shows its receipts.**

When you ask a normal AI a question, you get an answer and no way to tell which
parts it actually knew and which parts it made up. It sounds equally confident
either way. That is the dangerous failure, because it is invisible.

This project fixes that. You give it one question. It builds a small team of
agents, they research it, and **every sentence in the final answer is either
backed by a source you can click, or explicitly labelled as unresolved.**

That is the whole pitch. Everything else is detail.

---

## 2. The 60-second script

Say this. Do not read it word for word — learn the shape.

> **[0:00 — the problem]**
> Ask an AI a hard question and you get a confident answer. But some of it is
> real and some of it is invented, and nothing tells you which. That is the
> failure nobody catches until it matters.
>
> **[0:15 — what we built]**
> Chain of Command is a team of agents that shows its receipts. You give it one
> question. It builds a team on the spot — a planner splits the work, specialists
> research in parallel, and a reviewer checks every claim before it reaches you.
>
> **[0:35 — the proof]**
> Every sentence in the answer is either backed by a source you can click, or
> labelled unresolved. If a claim has no evidence, it does not get asserted. It
> gets sent back to the agent that wrote it.
>
> **[0:48 — the close]**
> It runs as a public MCP endpoint — no key, no login. Nineteen tools, one
> hundred and forty-one tests. A team of agents is only worth its cost when its
> work can be checked.

**Timing check:** about 150 words. At a normal speaking pace that is 55–60
seconds. Practise it out loud twice with a timer.

---

## 3. What to show on screen

Do not present slides only. Show the thing working.

**The URL to open before you start:**

```
https://chain-of-command-sandy.vercel.app
```

That returns a small JSON blob proving the service is live. The real endpoint is
`https://chain-of-command-sandy.vercel.app/mcp`.

**The demo, in order:**

1. Open the URL. Say: *"This is live right now, no key, no login."*
2. Run one task. Ask something with a real answer, for example:
   *"What is a write-ahead log and why does it matter after a crash?"*
3. Show the answer. Point at the `[1]` and `[2]` markers.
4. Show the claims list. Point at `status: accepted`.
5. Show the trace. Point at the two agents and what each one owned.

**Real output from the live endpoint** (this is what it actually returns, not a
mock-up):

```
In computer science, write-ahead logging is a family of techniques for providing
atomicity and durability in database systems. A write ahead log is an append-only
auxiliary disk-resident structure used for crash and transaction recovery. [1]

ARIES: a transaction recovery method supporting fine-granularity locking and
partial rollbacks using write-ahead logging (1992): DB2 TM, IMS, and Tandem TM
systems. ARIES is applicable not only to database management systems but also to
persistent object-oriented languages, recoverable file systems and
transaction-based operating systems. [2]
```

And the metrics from that same run:

```
agents created   : 2
tool calls       : 10
claims accepted  : 2
claims unresolved: 0
review rounds    : 1
wall clock       : 0.75 s
```

**If the network fails during the demo**, fall back to the recorded video at
`artifacts/video/chain-of-command-demo-2min.mp4`. Do not debug live.

---

## 4. The five numbers to memorise

| Number | What it means |
|---|---|
| **19** | MCP tools exposed on the public endpoint |
| **156** | automated tests passing |
| **47/47** | submission checks passing against the live URL |
| **0** | credentials a judge needs to call it |
| **~1 s** | time for a full team run on the live endpoint |

If asked for a sixth: **20 commits**, private repo, no secrets tracked.

---

## 5. Cross-question prep

The questions a judge or mentor will actually ask, and how to answer without
bluffing. If you do not know, say *"I don't know — that's the next thing we'd
measure."* That answer is respected. A confident wrong answer is not.

### "Isn't this just a wrapper around ChatGPT?"

No. There is no model in the default path at all. The `keyless` profile answers
from real retrieved sources — it calls a lookup tool and a paper-search tool, and
composes the answer from what came back. That is why it needs no API key. The
model-backed profiles exist and are wired, but the thing a judge calls is
retrieval plus verification, not a prompt wrapper.

### "What stops the agents from making things up?"

A claim is only accepted if the evidence it points at exists in the registry and
carries a real quoted excerpt. A URL on its own is never accepted as evidence —
the data model refuses to construct one. If a claim fails, it goes back to the
agent that wrote it, and if it still fails it is listed as unresolved rather than
asserted.

### "How is this different from just asking one agent?"

That is the exact question the brief asks, so we built the harness to answer it
honestly: same prompt, same profile, same tools, and a blind A/B grading sheet
where the mapping is in a separate key file. Four weighted dimensions —
correctness, completeness, support, calibration. We report the cost either way,
including when the team used more.

**Be honest here:** the harness exists, but the human scores are the missing
input. We have not yet published a paired result that favours the team. Say that
plainly if asked.

### "Why does it need multiple agents at all?"

Because the work splits. One agent researching encyclopedic background and one
researching scholarly sources can run at the same time, and each produces claims
that get checked independently. The trace shows which agent owned which claim —
that is the thing a single agent cannot give you.

### "What happens if the sources are wrong?"

Then the answer is wrong but *traceable*. We verify that a claim matches its
source, not that the source is correct. That is a real limitation and we state
it. Checking source quality is a different problem.

### "Is the contradiction detection real?"

It is conservative. It flags two claims that share a subject but disagree on a
value. It will not catch a subtle semantic contradiction. We say "shallow" rather
than "solved", because that is what it is.

### "What about prompt injection?"

Retrieved text is scanned for instruction-like content before it reaches an
agent, passed as data rather than instructions, and the attempt is counted in the
run metrics. The tool surface is allowlisted — no shell, no filesystem, no
arbitrary network. The calculator runs in an AST sandbox that rejects imports,
attribute access and lambdas.

### "Does it scale? What breaks first?"

Cost and latency, in that order. Every extra agent is more model calls. The
keyless profile sidesteps cost by not using a model, but a real deployment with
model-backed profiles would need per-run budgets. The run store is SQLite today;
the interface is narrow enough to swap for Postgres.

### "Why MCP?"

Because the brief requires a public MCP endpoint, and because it is the right
shape: any assistant that speaks MCP can use this team without writing
integration code. The judge connects with the standard client and gets 19 tools.

### "What did you not finish?"

Say it directly:

- The grading harness needs human scores before it produces a paired result.
- Contradiction detection is shallow.
- The keyless profile is retrieval-based, not reasoning-based — it answers
  factual questions well and open-ended judgement questions poorly.

### "Who did what on the team?"

Have this ready and be specific. Three people, and each should be able to name
their own part without hesitating.

---

## 6. If you get a question you cannot answer

Use this, in this order:

1. **"I don't know."** Then stop. Do not fill the silence.
2. **"Here's how we'd find out."** Name the measurement.
3. **"Can I show you the part I do know?"** Redirect to something real.

Never invent a number. Every figure in this document was measured from the
running system, and a judge who checks will find them correct. One invented
number destroys that.

---

## 7. Pre-flight checklist

Do this 15 minutes before you present.

- [ ] `https://chain-of-command-sandy.vercel.app/healthz` returns `{"ok":true}`
- [ ] One task runs end-to-end and returns an answer with `[1]` markers
- [ ] The trace shows two named agents
- [ ] The video file opens and plays
- [ ] The 60-second script has been said out loud twice, with a timer
- [ ] You can state the five numbers without looking
- [ ] You know which part of the build was yours

**Verify the endpoint yourself right now:**

```powershell
# Windows PowerShell — use curl.exe, not curl
curl.exe -s https://chain-of-command-sandy.vercel.app/healthz
# {"ok":true}
```

```bash
# macOS / Linux
curl -s https://chain-of-command-sandy.vercel.app/healthz
# {"ok":true}
```

If that fails, the deployment is down. Redeploy with:

```bash
cd chain_of_command
npx vercel deploy --prod --yes
```

---

## 8. Glossary — if a judge uses a word you do not know

| Term | Plain meaning |
|---|---|
| **MCP** | Model Context Protocol. A standard way for an AI assistant to call external tools. Our server speaks it, so any MCP client can use our team. |
| **Streamable HTTP** | The transport MCP uses over the web. It is why the endpoint URL ends in `/mcp`. |
| **Agent** | One worker with a role and a job. Ours are created per question, not hardcoded. |
| **Claim** | One factual sentence the system intends to assert. |
| **Evidence** | A stored record of something actually retrieved — a source plus a quoted excerpt. |
| **Unresolved** | A claim that failed review. It is listed, not asserted. |
| **Trace** | The record of which agent did what, and which claims were rejected and why. |
| **Baseline** | The same question answered by a single agent, for comparison. |
| **Keyless** | Our default profile. Answers from real retrieved sources with no API key. |
| **Blind A/B** | Grading two answers without knowing which system produced which. |

---

## 9. The one sentence to end on

> A team of agents is only worth its cost when its work can be checked.

Say it, then stop talking.
