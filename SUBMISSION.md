# Submission checklist

The four things SEED Hackathon 2026 requires, and exactly where this project
stands on each.

Run this at any time to see the machine-checked status:

```bash
python scripts/validate_submission.py
```

---

## Live links

| What | Where |
|---|---|
| **GitHub repo** (private) | https://github.com/UniquePratham/chain-of-command |
| **Docker image** (public) | `docker pull uniquepratham/chain-of-command:latest` |
| **Slides** | `artifacts/slides/chain-of-command-deck.pdf` |
| **Video** | `artifacts/video/chain-of-command-demo.mp4` |

---

## 1. A working MCP endpoint — publicly hosted, no login, no key

**Status: built, containerised, published. One deploy click remains.**

The server is ready and verified. It answers on `/mcp` over Streamable HTTP and
needs no credential.

- Verified locally: 47/47 checks pass against the published Docker image.
- Verified with the official MCP client over HTTP: 18 tools, task runs, result,
  trace and baseline all return.

**What remains:** a host. The image is public, so any of these takes minutes:

```bash
# Render: New > Blueprint > pick the repo (reads render.yaml)
# Fly:    fly launch --no-deploy --copy-config && fly deploy
# Any VPS: docker run -p 8080:8080 -e PORT=8080 uniquepratham/chain-of-command
```

Then confirm from a different network:

```bash
python scripts/validate_submission.py https://your-url/mcp
```

**The endpoint you send must end in `/mcp`.**

---

## 2. Presentation material on the Google Form

**Status: finished.**

- `artifacts/slides/chain-of-command-deck.pdf` — 12 slides, cinematic motion.
- `artifacts/video/chain-of-command-demo.mp4` — 18.5 s, real CLI and dashboard.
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

## Before you send anything

- [x] Endpoint code is public, containerised and verified
- [x] Docker image published and pullable
- [x] Slides and demo video finished
- [x] Repo pushed, private, 13 commits, no secrets
- [ ] Endpoint deployed to a public https host
- [ ] `python scripts/validate_submission.py https://your-url/mcp` passes 47/47
- [ ] Collaborator invited in the GitHub web UI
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

