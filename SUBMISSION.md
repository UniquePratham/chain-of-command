# Submission checklist

The four things SEED Hackathon 2026 requires, and exactly where this project
stands on each.

Run this at any time to see the machine-checked status:

```bash
python scripts/validate_submission.py
```

---

## 1. A working MCP endpoint — publicly hosted, no login, no key

**Status: built and verified locally. Needs one deploy step (yours).**

The server is ready. It runs as a container, answers on `/mcp` over Streamable
HTTP, and needs no credential.

- Verified locally: 47/47 checks pass against a running container.
- Verified with the official MCP client over HTTP: 18 tools, task runs, result,
  trace and baseline all return.

**What you must do:** deploy it. Follow `docs/DEPLOY.md`. Render is the shortest
path (free, no card, ~3 minutes).

Then confirm from a different network:

```bash
python scripts/validate_submission.py https://your-url/mcp
```

**The endpoint you send must end in `/mcp`.**

---

## 2. Presentation material on the Google Form

**Status: outline and script ready. Needs your slides and a recording.**

- `docs/PITCH.md` — slide-by-slide outline with the numbers to quote.
- `docs/demo-script.md` — the 7-minute live walkthrough.

The form arrives before the finale. Have the deck and a 3-minute recording
finished before it does, so submitting is a five-minute job.

Submit one labelled entry per item: "pitch deck", "3-minute demo video".

---

## 3. Every GitHub repo shared with tech@seedglobaleducation.com

**Status: repository initialised with history. Needs a push (yours).**

The repo has 11 commits with meaningful messages, `.env` excluded, and no
secrets in tracked files.

**What you must do:**

```bash
# create an empty repo on GitHub first, then:
git remote add origin https://github.com/<you>/chain-of-command.git
git push -u origin main
```

Then either:

- **Public repo:** send the link to tech@seedglobaleducation.com, or
- **Private repo:** Settings → Collaborators → Add people →
  `tech@seedglobaleducation.com` → send the invite, then send the link.

Do not send a zip or a Drive folder. They need the repository with its history.

---

## 4. Mentor call booked and attended

**Status: yours to do. This is the disqualification rule.**

The booking link arrives after the prototyping phase ends on 2 December. Book as
early as you can, and attend. Booking and not showing up counts the same as never
booking.

Bring the build to the call. `docs/demo-script.md` is written for exactly that.

---

## Before you send anything

- [ ] Endpoint is public https, ends in `/mcp`, answers from any network
- [ ] `python scripts/validate_submission.py https://your-url/mcp` passes 47/47
- [ ] Endpoint opens with no login, no key, no token
- [ ] Every tool works — tested with a real MCP client, not curl
- [ ] Slides and demo video finished
- [ ] Repo pushed, shared with tech@seedglobaleducation.com
- [ ] Mentor call booked **and attended**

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
