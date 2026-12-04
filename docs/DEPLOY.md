# Deploy the public MCP endpoint

The submission rules require a **public https endpoint** using **Streamable
HTTP**, reachable from anywhere, with **no login, no key and no token**.

This project is ready for that. Pick one host below. Render is the shortest path
because it needs no card and no CLI.

---

## Option A — Render (recommended, free, no card)

1. Push this repo to GitHub (see `SUBMISSION.md`).
2. Go to <https://dashboard.render.com/blueprints>.
3. **New Blueprint Instance** → pick your repo.
4. Render reads `render.yaml` and creates the service.
5. Wait for the first deploy (about 3 minutes).
6. Your endpoint is:

```
https://<service-name>.onrender.com/mcp
```

7. Verify it:

```bash
python scripts/validate_submission.py https://<service-name>.onrender.com/mcp
```

**Free-tier caveat:** Render's free web service sleeps after 15 minutes idle and
takes ~30 s to wake. A judge's first connection may time out. Two ways to avoid
that:

- Open the URL in a browser 5 minutes before judging to warm it, or
- Upgrade to the $7/month Starter plan for the finale week.

---

## Option B — Fly.io (free allowance, needs a card)

```bash
fly launch --no-deploy --copy-config --name chain-of-command
fly deploy
fly open
```

Your endpoint:

```
https://chain-of-command.fly.dev/mcp
```

`fly.toml` already sets `min_machines_running = 1`, so the machine stays warm.

---

## Option C — Docker anywhere (VPS, Railway, Koyeb, Cloud Run)

The image is published, so no build is needed:

```bash
docker run -p 8080:8080 -e PORT=8080 uniquepratham/chain-of-command:latest
```

Or build it yourself:

```bash
docker build -t chain-of-command .
docker run -p 8080:8080 -e PORT=8080 chain-of-command
```

The image defaults to the `keyless` profile, so no key is needed. Any host that
runs a container and injects `$PORT` will work.

---

## Option D — Vercel

`vercel.json` and `api/index.py` are included.

```bash
npx vercel --prod
```

Your endpoint:

```
https://<project>.vercel.app/mcp
```

Note: Vercel's Python runtime is serverless, so a background task started by
`run_task` may not survive between invocations. The `keyless` profile answers in
a few seconds, which usually fits, but Render or Fly is safer for a long task.

---

## What the endpoint must answer

| Path | Purpose |
|---|---|
| `GET /` | Plain JSON status, so a host health check passes |
| `GET /healthz` | `{"ok": true}` |
| `POST /mcp` | The MCP Streamable HTTP endpoint |

---

## Verify from a clean machine

The point of the rule is that it works from *anywhere*, not just your laptop.
After deploying, run this from a different network (phone hotspot is fine):

```bash
python scripts/validate_submission.py https://your-url/mcp
```

It connects with no credentials, lists the tools, runs a task, polls it, reads
the result and the trace, and runs the single-agent baseline. All 47 checks must
pass.

You can also paste the URL into the official MCP Inspector:

```bash
npx @modelcontextprotocol/inspector
```

Choose **Streamable HTTP**, paste `https://your-url/mcp`, connect. You should see
19 tools.

---

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `COC_PROFILE` | `keyless` | Which model profile to use |
| `COC_PROFILES_FILE` | `/app/profiles.json` | Path to the profile definitions |
| `COC_DB` | `/tmp/coc_runs.db` | Run store location |
| `PORT` | `8080` | Port the host injects |

No key is required. If you want live models, add `OPENROUTER_API_KEY` and set
`COC_PROFILE=small`, but the endpoint must still work with `keyless` for judging.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `unknown model profile 'keyless'` | `COC_PROFILES` missing or mangled | Ship `profiles.json` and set `COC_PROFILES_FILE` |
| First request times out | Free tier cold start | Warm the URL before judging |
| `404` on `/mcp` | Wrong path | The endpoint ends in `/mcp`, not `/` |
| `406 Not Acceptable` | Client did not send `Accept: application/json, text/event-stream` | Use a real MCP client, not curl |
| Tools list is empty | Server started but the app failed to import | Check the host logs for an import error |
