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

from starlette.responses import JSONResponse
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


# The demo page runs the same runtime as the MCP tools, so the two cannot drift.
app.state.coc_store = _store

# Insert the plain routes ahead of the MCP mount so a host health check passes
# without speaking MCP.
app.router.routes.insert(0, Route("/healthz", _healthz, methods=["GET"]))
app.router.routes.insert(0, Route("/mcp-config.json", _config, methods=["GET"]))
app.router.routes.insert(0, Route("/api/run", api_run, methods=["POST"]))
app.router.routes.insert(0, Route("/api/health", api_health, methods=["GET"]))
app.router.routes.insert(0, Route("/", page, methods=["GET"]))
