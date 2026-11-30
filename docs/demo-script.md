# Demo script (7 minutes)

The point is not that agents talk to each other. It is that a claim without
support gets caught, and that the caller can see the evidence.

## Before you start

```bash
cd chain_of_command
python -m coc.cli profiles
```

Confirm `replay` is listed. It needs no key and no network, so the demo cannot
be derailed by a rate limit.

## 0:00 — Frame it (30s)

> One agent on a large task forgets what it decided, contradicts itself, and
> fills gaps with sentences that sound as confident as the sourced ones. We
> answer one prompt by building a team for it, and every claim in the answer
> either carries its evidence or is marked unresolved.

## 0:30 — Connect from an assistant we did not write (60s)

```bash
python -m coc.cli serve --transport stdio
```

Show the client config from the README. Point out that the assistant is the
caller's, with the caller's model and keys. Call `list_model_profiles` and note
that it returns model names and a `key_configured` boolean, never a key.

## 1:30 — Submit a task (60s)

Call `run_team_task` with a prompt the judges have not seen. Show the returned
`run_id` and the profile it used.

While it runs, show `get_run_status`.

## 2:30 — Show the team was built for this prompt (60s)

Open the report. Point at `agents_created` and the claim list. Emphasise: the
roles came from the prompt, not from a menu. There is no medical agent, no
travel agent, no finance agent in the codebase.

## 3:30 — The part that matters: evidence (120s)

Pick a claim. Call `get_run_evidence` for it. Show:

1. the claim text,
2. the source reference (a DOI or URL),
3. the quoted excerpt that supports it.

> The claim is not "the model said so". It is a stored passage with a locator.

Then show the dashboard:

```bash
python -m coc.cli dashboard
```

Open `artifacts/dashboard/index.html`. Every claim is colour-coded by status and
carries its excerpt.

## 5:30 — Show the failure path (45s)

Run with `--rounds 0`. Show that claims come back `unresolved` and the answer
says so instead of asserting them.

> When we cannot support something, we say so. That is the whole design.

## 6:15 — The comparison (45s)

```bash
python -m coc.cli compare "your prompt" --profile replay
```

Show the cost ratio honestly, including that the team used more calls.

> We are not claiming the team is cheaper. We are claiming it is checkable, and
> we publish the paired numbers either way.

## If a judge asks for a domain we have not tested

Run it live with `--profile small`. If the free tier is rate-limited, say so
plainly and fall back to `replay`, explaining that replay serves recorded
real-model output rather than a mock.

## Failure modes to have ready

| Situation | Response |
|---|---|
| Rate limit (429) | Switch to `replay`. Say it serves recorded real output. |
| No credit (402) | Same. The provider caps `max_tokens` so this is rare. |
| A claim is unresolved | That is the feature. Show the reason in the review table. |
| Judge asks "is this just a wrapper?" | Show `registry.py` validation and the citation stripper. |
