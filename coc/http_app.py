"""HTTP entry point for public hosting.

The submission rules require a public https endpoint using the Streamable HTTP
transport, usually ending in `/mcp`, with no login and no key.

This module exposes the MCP server as an ASGI app so any host that runs a
Python web process can serve it:

    uvicorn coc.http_app:app --host 0.0.0.0 --port $PORT

It also serves a plain health endpoint at `/` so a host's health check passes
before the MCP route is exercised.
"""

from __future__ import annotations

import os

from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from mcp.server.transport_security import TransportSecuritySettings

from .dotenv import load_dotenv
from .server import build_server
from .store import RunStore
from .web import api_health, api_run, page

load_dotenv(".env")


def _truthy(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


def _transport_security() -> TransportSecuritySettings | None:
    """Allow the deployed host through the SDK's DNS-rebinding guard.

    The SDK enables rebinding protection whenever `host` is a loopback address,
    and then rejects any other Host header with 421. That default is right for a
    laptop and fatal for a public deployment, so a host allowlist is read from
    the environment. With no allowlist and a non-loopback `host`, the SDK leaves
    protection off.
    """
    allowed = [
        h.strip()
        for h in os.environ.get("COC_ALLOWED_HOSTS", "").split(",")
        if h.strip()
    ]
    if not allowed:
        return None
    origins = [
        o.strip()
        for o in os.environ.get("COC_ALLOWED_ORIGINS", "").split(",")
        if o.strip()
    ]
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed,
        allowed_origins=origins,
    )

# A file-backed store survives a restart, which matters when a judge polls a
# task across a redeploy. Falls back to memory if the path is not writable.
_db_path = os.environ.get("COC_DB", "coc_runs.db")
try:
    _store = RunStore(_db_path)
except Exception:  # noqa: BLE001 - a read-only filesystem must not break startup
    _store = RunStore(":memory:")

_server = build_server(_store)

# The MCP SDK builds a Starlette app for the Streamable HTTP transport. Its
# default path is `/mcp`, which is what the submission rules expect.
#
# `stateless_http` matters on a serverless host: there is no process to hold a
# session between requests, so each POST must stand alone. It is also the safer
# default for a judge who opens the endpoint from a fresh client.
app = _server.streamable_http_app(
    stateless_http=_truthy("COC_STATELESS_HTTP", "1"),
    json_response=_truthy("COC_JSON_RESPONSE", "0"),
    transport_security=_transport_security(),
    host=os.environ.get("COC_BIND_HOST", "0.0.0.0"),
)


async def _root(request):  # noqa: ANN001, ANN201
    return JSONResponse(
        {
            "service": "chain-of-command",
            "status": "ok",
            "mcp_endpoint": "/mcp",
            "transport": "streamable-http",
            "auth": "none",
            "default_profile": os.environ.get("COC_PROFILE", "keyless"),
            "demo": "/",
            "config": "/mcp-config.json",
        }
    )


async def _healthz(request):  # noqa: ANN001, ANN201
    return JSONResponse({"ok": True})


async def _config(request):  # noqa: ANN001, ANN201
    """Serve the MCP config a client needs, built from the request's own host.

    A judge should not have to edit a URL by hand. The file is generated from
    the host that served it, so it is correct wherever this is deployed.
    """
    host = request.headers.get("host", "localhost")
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    return JSONResponse(
        {
            "mcpServers": {
                "chain-of-command": {
                    "type": "http",
                    "url": f"{scheme}://{host}/mcp",
                }
            }
        }
    )


async def _mcp_landing(request):  # noqa: ANN001, ANN201
    """Answer a browser GET on /mcp with an explanation instead of a hang.

    A GET on the MCP route opens a server-sent-events stream and holds it open,
    which is correct for a client and looks broken in a browser tab: the page
    spins forever. A real MCP client always sends `Accept: text/event-stream`
    and usually a session header, so those requests are passed through to the
    transport. Anything else gets a short page saying what this URL is.
    """
    accept = request.headers.get("accept", "")
    if "text/event-stream" in accept:
        return None  # let the MCP transport handle it

    host = request.headers.get("host", "localhost")
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    base = f"{scheme}://{host}"
    return HTMLResponse(
        f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chain of Command — MCP endpoint</title>
<style>
 body {{ margin:0; background:#fbfaf7; color:#3f4650;
        font:16px/1.65 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; }}
 .w {{ max-width:640px; margin:0 auto; padding:64px 24px; }}
 h1 {{ color:#101318; font-size:26px; letter-spacing:-.02em; margin:0 0 8px; }}
 p {{ margin:0 0 18px; }}
 code {{ font-family:ui-monospace,Consolas,monospace; font-size:14px;
         background:#f0efec; padding:2px 6px; border-radius:4px; color:#1a6b58; }}
 pre {{ background:#f0efec; padding:14px 16px; border-radius:8px; overflow-x:auto;
        font-size:13px; line-height:1.5; }}
 a {{ color:#1a6b58; }}
 .note {{ border-left:3px solid #1a6b58; padding-left:16px; color:#6e6e80; }}
</style></head><body><div class="w">
<h1>This is an MCP endpoint</h1>
<p>It speaks the Model Context Protocol over Streamable HTTP. It is not a web
page, so opening it in a browser shows nothing — a browser GET opens a stream
that stays open.</p>
<p class="note">If you want to <strong>use</strong> the product, go to
<a href="{base}/">{base}/</a> and type a question.</p>
<p>To connect a client, import this config:</p>
<pre>{{
  "mcpServers": {{
    "chain-of-command": {{
      "type": "http",
      "url": "{base}/mcp"
    }}
  }}
}}</pre>
<p>Or download it: <a href="{base}/mcp-config.json">{base}/mcp-config.json</a></p>
<p>Tools: <code>run_task</code>, <code>get_task_status</code>,
<code>get_task_result</code>, <code>get_task_trace</code>,
<code>run_single_agent</code>, and 13 more. No key, no login.</p>
</div></body></html>""",
        status_code=200,
    )


# The demo page runs the same runtime as the MCP tools, so the two cannot drift.
app.state.coc_store = _store

# Insert the plain routes ahead of the MCP mount so a host health check passes
# without speaking MCP.
app.router.routes.insert(0, Route("/healthz", _healthz, methods=["GET"]))
app.router.routes.insert(0, Route("/mcp-config.json", _config, methods=["GET"]))
app.router.routes.insert(0, Route("/api/run", api_run, methods=["POST"]))
app.router.routes.insert(0, Route("/api/health", api_health, methods=["GET"]))
app.router.routes.insert(0, Route("/", page, methods=["GET"]))


# A browser GET on /mcp would open an SSE stream and hang the tab. Intercept it
# before the MCP mount and answer with an explanation; a real client sends
# `Accept: text/event-stream` and is passed straight through.
_mcp_route = next(
    (r for r in app.router.routes if getattr(r, "path", "") == "/mcp"), None
)

if _mcp_route is not None:
    _mcp_inner = _mcp_route.app

    async def _mcp_guard(scope, receive, send):  # noqa: ANN001, ANN202
        if scope["type"] == "http" and scope["method"] == "GET":
            headers = dict(scope.get("headers") or [])
            accept = headers.get(b"accept", b"").decode("latin-1")
            if "text/event-stream" not in accept:
                from starlette.requests import Request as _Request

                response = await _mcp_landing(_Request(scope, receive))
                await response(scope, receive, send)
                return
        await _mcp_inner(scope, receive, send)

    _mcp_route.app = _mcp_guard
