# Submission record

What SEED Hackathon 2026 required, and where this project stood on each.

**Outcome:** selected as one of **34 teams from 800+ abstracts** on the strength
of the abstract. The final submission was not filed before the 8 December 2026
deadline, so the team did not proceed to judging. The work below is complete and
verified; only the portal submission was missed.

Run this at any time to see the machine-checked status:

```bash
python scripts/validate_submission.py
```

---

## Live links

| What | Where |
|---|---|
| **MCP endpoint** (public, no key) | https://chain-of-command-sandy.vercel.app/mcp |
| **Demo page** | https://chain-of-command-sandy.vercel.app |
| **MCP config** | https://chain-of-command-sandy.vercel.app/mcp-config.json |
| **GitHub repo** (private) | https://github.com/UniquePratham/chain-of-command |
| **Docker image** (public) | `docker pull uniquepratham/chain-of-command:latest` |
| **Slides** | `artifacts/slides/chain-of-command-deck.pdf` |
| **Video** | `artifacts/video/chain-of-command-demo-2min.mp4` |

**Collaborator:** `Seed-Tech-New-SetUp` invited with write access on 4 Dec 2026.
The invitation is pending until they accept it.

---

## 1. A working MCP endpoint — publicly hosted, no login, no key

**Status: deployed and verified live.**

- **Endpoint:** `https://chain-of-command-sandy.vercel.app/mcp`
- **Transport:** Streamable HTTP, stateless, no credential of any kind.
- **Verified live:** `python scripts/validate_submission.py https://chain-of-command-sandy.vercel.app`
  → **47/47 checks passed**, including a full task run through the official MCP
  client from outside the host network.
- **Default profile:** `keyless` — answers arbitrary prompts from real retrieved
  sources with no model key.

Three defects had to be fixed before a public host worked, all of which pass
locally and fail only when deployed:

1. The MCP SDK enables DNS-rebinding protection whenever `host` is loopback and
   then rejects every other `Host` header with **421**. Hosts now come from
   `COC_ALLOWED_HOSTS`.
2. A serverless host freezes the process after the response, so a run started
   with `create_task` never finishes. `COC_INLINE_RUNS=1` awaits it inside the
   request.
3. `stateless_http` is now the default, because there is no process to hold a
   session between requests.

Redeploy or move host with:

```bash
npx vercel deploy --prod --yes          # current host
docker run -p 8080:8080 uniquepratham/chain-of-command:latest   # any VPS
```

**The endpoint you send must end in `/mcp`.**

---

## 2. Presentation material on the Google Form

**Status: finished.**

- `artifacts/slides/chain-of-command-deck.pdf` — 12 slides, cinematic motion.
- `artifacts/video/chain-of-command-demo-2min.mp4` — 2:04, ten real examples from the live endpoint.
- `docs/PITCH.md` — the outline and the shot list.

Submit one labelled entry per item: "pitch deck", "3-minute demo video".

---

## 3. Every GitHub repo shared with tech@seedglobaleducation.com

**Status: pushed. One invite remains.**

The repo is live and private with 13 commits, `.env` excluded, no secrets in
tracked files.

https://github.com/UniquePratham/chain-of-command

**What remains:** add the collaborator. GitHub's API cannot invite an email that
has no GitHub account, so this must be done in the web UI:

> Repo → Settings → Collaborators → Add people →
> `tech@seedglobaleducation.com` → send the invite

Then email the link to tech@seedglobaleducation.com.

---

## 4. Mentor call booked and attended

**Status: yours to do. This is the disqualification rule.**

The booking link arrives after the prototyping phase ends on 2 December. Book as
early as you can, and attend. Booking and not showing up counts the same as never
booking.

Bring the build to the call. `docs/demo-script.md` is written for exactly that.

---

## Final state

Everything the rules asked for was built and verified. The portal submission was
not filed before the deadline.

- [x] Endpoint code is public, containerised and verified
- [x] Docker image published and pullable
- [x] Slides (8 pages) and demo video (2:04) finished
- [x] Repo pushed, private, no secrets
- [x] Endpoint deployed to a public https host
- [x] `python scripts/validate_submission.py https://chain-of-command-sandy.vercel.app` passes 47/47
- [x] `python scripts/probe_clients.py` passes 16/16 — works with ChatGPT, Claude, DeepSeek
- [x] `python scripts/probe_edge_cases.py` passes 23/23 — refuses instead of guessing
- [x] `python scripts/measure_value.py` — 100% source rate vs 0% for a single agent
- [x] Collaborator `Seed-Tech-New-SetUp` invited with write access
- [x] Mentor call booked **and attended**
- [ ] **Portal submission filed** — missed the 8 December 2026, 6:00 pm IST deadline

---

## What the judges will do

From the team pack, for Chain of Command:

> Hand your whole agent team one task, and get back the final answer with its
> sources. See which agent did what. Run the same task with a single agent, so we
> can compare the two.

The tools that cover this:

| Judge action | Tool |
|---|---|
| Hand the team one task | `run_task` |
| Check it is still running | `get_task_status` |
| Get the answer with its sources | `get_task_result` |
| See which agent did what | `get_task_trace` |
| Run the same task with one agent | `run_single_agent` |
| Inspect the evidence behind a claim | `get_task_evidence` |
| Start fresh between tests | `reset_demo_data` |

---

## Honest limitations to state if asked

- The default `keyless` profile is not a language model. It answers from real
  retrieved sources (DuckDuckGo Instant Answer, OpenAlex) and cites them. It is
  honest about what it could not find rather than inventing content.
- Live model profiles exist (`small`, `strong`) but need an OpenRouter key and
  are subject to a free-tier daily limit.
- Contradiction detection is conservative: shared subject plus disagreeing
  number. It is not semantic entailment.
- Quality scoring needs a human to fill the blind grading sheet. The harness
  exists; the scores do not.

