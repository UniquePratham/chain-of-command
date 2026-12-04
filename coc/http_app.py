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

    Origins matter as much as hosts. A browser-based client — ChatGPT's
    connector, an inspector in a tab — sends an `Origin` header, and the SDK
    rejects any origin it does not recognise with `403 Invalid Origin header`.
    That is why a server can pass every local test and still fail to connect
    from ChatGPT. The allowlist therefore defaults to `*` when hosts are set:
    this endpoint is public and credential-free by design, so there is no
    same-origin secret for a cross-origin request to steal.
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
        for o in os.environ.get("COC_ALLOWED_ORIGINS", "*").split(",")
        if o.strip()
    ]
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed,
        allowed_origins=origins or ["*"],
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
    # JSON responses are the safer default: a client that asked for JSON gets
    # JSON, and a client that asked for a stream still gets a stream because the
    # transport honours the Accept header it was given.
    json_response=_truthy("COC_JSON_RESPONSE", "1"),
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


async def _asset(request):  # noqa: ANN001, ANN201
    """Serve the logo files so the page and the favicon can reference them."""
    from pathlib import Path

    from starlette.responses import FileResponse

    name = request.path_params["name"]
    allowed = {
        "logo-mark.png",
        "logo-mark-dark.png",
        "logo-lockup.png",
        "logo-lockup-dark.png",
        "logo-512.png",
        "logo-512-paper.png",
        "favicon-32.png",
        "favicon.ico",
    }
    if name not in allowed:
        return JSONResponse({"error": "not found"}, status_code=404)
    path = Path(__file__).resolve().parents[1] / "assets" / "logo" / name
    if not path.exists():
        return JSONResponse({"error": "not found"}, status_code=404)
    return FileResponse(path, headers={"Cache-Control": "public, max-age=86400"})


# The demo page runs the same runtime as the MCP tools, so the two cannot drift.
app.state.coc_store = _store

# Insert the plain routes ahead of the MCP mount so a host health check passes
# without speaking MCP.
app.router.routes.insert(0, Route("/healthz", _healthz, methods=["GET"]))
app.router.routes.insert(0, Route("/mcp-config.json", _config, methods=["GET"]))
app.router.routes.insert(0, Route("/api/run", api_run, methods=["POST"]))
app.router.routes.insert(0, Route("/api/health", api_health, methods=["GET"]))
app.router.routes.insert(0, Route("/logo/{name}", _asset, methods=["GET"]))


async def _favicon(request):  # noqa: ANN001, ANN201
    from pathlib import Path

    from starlette.responses import FileResponse

    path = Path(__file__).resolve().parents[1] / "assets" / "logo" / "favicon.ico"
    if not path.exists():
        return JSONResponse({"error": "not found"}, status_code=404)
    return FileResponse(path, headers={"Cache-Control": "public, max-age=86400"})


app.router.routes.insert(0, Route("/favicon.ico", _favicon, methods=["GET"]))


class _StripOrigin:
    """Remove the Origin header before the MCP transport validates it.

    The SDK's DNS-rebinding guard rejects any Origin it does not recognise with
    `403 Invalid Origin header`, and it has no wildcard support. A browser-based
    client — ChatGPT's connector, an inspector in a tab — always sends one, so
    the server passes every local test and still fails to connect from ChatGPT.

    Origin checking exists to stop a malicious page from driving a server that
    holds a same-origin secret. This endpoint has no secret: it is public and
    credential-free by design, and every tool is safe to call from anywhere. So
    the header is dropped rather than allowlisted, which also keeps the
    allowlist from having to track every client's origin.
    """

    def __init__(self, app):  # noqa: ANN001
        self.app = app

    async def __call__(self, scope, receive, send):  # noqa: ANN001, ANN202
        if scope["type"] == "http":
            scope = dict(scope)
            scope["headers"] = [
                (k, v) for k, v in scope.get("headers", []) if k.lower() != b"origin"
            ]
        await self.app(scope, receive, send)


class _NormaliseAccept:
    """Make the Accept header acceptable to the transport, whatever the client sent.

    The SDK requires `application/json` when JSON responses are enabled, and
    both `application/json` and `text/event-stream` otherwise. Clients differ:
    Claude Desktop sends both, DeepSeek and other OpenAI-compatible clients send
    JSON only, and some send SSE only. A 406 for a header the client cannot
    change is a connection that never happens.

    The header is widened to include both types rather than rejected, and the
    client's preference is recorded on the scope so the response can honour it.
    A client that asked for JSON gets JSON; a client that asked for a stream
    gets a stream.
    """

    def __init__(self, app):  # noqa: ANN001
        self.app = app

    async def __call__(self, scope, receive, send):  # noqa: ANN001, ANN202
        if scope["type"] == "http" and scope["method"] == "POST":
            scope = dict(scope)
            headers = list(scope.get("headers", []))
            accept = b""
            rest = []
            for k, v in headers:
                if k.lower() == b"accept":
                    accept = v
                else:
                    rest.append((k, v))
            low = accept.lower()
            wants_json = b"application/json" in low
            wants_sse = b"text/event-stream" in low
            # Record the preference so the response can match it.
            scope["coc_wants_json"] = wants_json and not wants_sse
            if not (wants_json and wants_sse):
                accept = b"application/json, text/event-stream"
            rest.append((b"accept", accept))
            scope["headers"] = rest
        await self.app(scope, receive, send)


class _PerRequestFormat:
    """Let each request choose JSON or SSE, instead of one server-wide setting.

    The transport decides the response format from `is_json_response_enabled`,
    which is fixed when the app is built. That means a server configured for
    JSON cannot stream, and a server configured for SSE cannot answer a client
    that only accepts JSON. Both are real clients.

    This middleware flips the flag for the duration of one request, based on the
    Accept header the client actually sent, then restores it. The transport
    reads the flag once, early in the request, so the swap is safe.
    """

    def __init__(self, app, manager):  # noqa: ANN001
        self.app = app
        self.manager = manager

    async def __call__(self, scope, receive, send):  # noqa: ANN001, ANN202
        if scope["type"] == "http" and scope["method"] == "POST":
            wants_json = scope.get("coc_wants_json")
            if wants_json is not None:
                original = self.manager.json_response
                self.manager.json_response = bool(wants_json)
                try:
                    await self.app(scope, receive, send)
                finally:
                    self.manager.json_response = original
                return
        await self.app(scope, receive, send)


# Middleware runs in reverse order of registration: the last one added is the
# outermost. `_NormaliseAccept` must run first so it can record the client's
# preference before `_PerRequestFormat` reads it.
_manager = getattr(_server, "session_manager", None) or getattr(
    _server._lowlevel_server, "_session_manager", None
)
if _manager is not None:
    app.add_middleware(_PerRequestFormat, manager=_manager)
app.add_middleware(_NormaliseAccept)
app.add_middleware(_StripOrigin)
app.router.routes.insert(0, Route("/", page, methods=["GET"]))

# A browser-based MCP client sends a CORS preflight before the real request.
# Without this, OPTIONS /mcp returns 405 and the client never sends the POST.
from starlette.middleware.cors import CORSMiddleware  # noqa: E402

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id", "mcp-session-id"],
    max_age=86400,
)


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
