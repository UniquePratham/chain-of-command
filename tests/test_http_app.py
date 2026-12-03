"""Tests for the public HTTP entry point.

The submission rules require a public endpoint with no key. Two things can
silently break that: the SDK's DNS-rebinding guard rejecting a real Host header,
and session state that a serverless host cannot keep between requests.
"""

from __future__ import annotations

import importlib

import pytest
from starlette.testclient import TestClient

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "pytest", "version": "1"},
    },
}
HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
}


def _app(monkeypatch, **env):
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    import coc.http_app as http_app

    return importlib.reload(http_app).app


def test_public_host_is_accepted(monkeypatch):
    """A deployed host must not be rejected by the loopback-only default."""
    app = _app(monkeypatch, COC_ALLOWED_HOSTS="")
    with TestClient(app) as client:
        response = client.post(
            "/mcp", json=INITIALIZE, headers={**HEADERS, "Host": "chain-of-command.vercel.app"}
        )
    assert response.status_code == 200, response.text


def test_allowlist_rejects_unknown_host(monkeypatch):
    """Turning protection on must still block a host that is not listed."""
    app = _app(monkeypatch, COC_ALLOWED_HOSTS="chain-of-command.vercel.app")
    with TestClient(app) as client:
        allowed = client.post(
            "/mcp", json=INITIALIZE, headers={**HEADERS, "Host": "chain-of-command.vercel.app"}
        )
        blocked = client.post(
            "/mcp", json=INITIALIZE, headers={**HEADERS, "Host": "evil.example.com"}
        )
    assert allowed.status_code == 200, allowed.text
    assert blocked.status_code == 421


def test_stateless_mode_serves_a_second_request(monkeypatch):
    """A serverless host has no process to hold a session, so each POST stands alone."""
    app = _app(monkeypatch, COC_STATELESS_HTTP="1", COC_ALLOWED_HOSTS="")
    with TestClient(app) as client:
        first = client.post("/mcp", json=INITIALIZE, headers=HEADERS)
        second = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            headers=HEADERS,
        )
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert "run_task" in second.text


def test_health_and_root_do_not_need_mcp(monkeypatch):
    """A host health check must pass without speaking the MCP protocol."""
    app = _app(monkeypatch, COC_ALLOWED_HOSTS="")
    with TestClient(app) as client:
        health = client.get("/healthz")
        root = client.get("/")
    assert health.status_code == 200
    assert health.json() == {"ok": True}
    # `/` is the demo page now, not a JSON blob. The service facts live on
    # /mcp-config.json and /healthz.
    assert root.status_code == 200
    assert "text/html" in root.headers["content-type"]


def test_demo_page_is_served(monkeypatch):
    """A judge who opens the URL must get something usable, not JSON."""
    app = _app(monkeypatch, COC_ALLOWED_HOSTS="")
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert "Chain of Command" in response.text
    assert "/api/run" in response.text


def test_config_is_generated_from_the_request_host(monkeypatch):
    """The config a judge downloads must point at the host that served it."""
    app = _app(monkeypatch, COC_ALLOWED_HOSTS="")
    with TestClient(app) as client:
        response = client.get("/mcp-config.json", headers={"Host": "example.test"})
    assert response.status_code == 200
    url = response.json()["mcpServers"]["chain-of-command"]["url"]
    assert url == "http://example.test/mcp"


def test_demo_api_runs_a_task(monkeypatch):
    """The page and the MCP tools must run the same runtime."""
    app = _app(monkeypatch, COC_ALLOWED_HOSTS="", COC_PROFILE="keyless")
    with TestClient(app) as client:
        response = client.post("/api/run", json={"prompt": "What is a Bloom filter?"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "completed"
    assert body["claims"]
    assert body["answer"].strip()


def test_demo_api_rejects_an_empty_prompt(monkeypatch):
    app = _app(monkeypatch, COC_ALLOWED_HOSTS="")
    with TestClient(app) as client:
        response = client.post("/api/run", json={"prompt": "   "})
    assert response.status_code == 400
    assert "prompt is required" in response.json()["error"]


def test_browser_get_on_mcp_explains_instead_of_hanging(monkeypatch):
    """A browser GET on /mcp opens an SSE stream and hangs the tab. It must
    answer with an explanation instead, while a real client still passes."""
    app = _app(monkeypatch, COC_ALLOWED_HOSTS="")
    with TestClient(app) as client:
        browser = client.get("/mcp", headers={"Accept": "text/html"})
        client_post = client.post("/mcp", json=INITIALIZE, headers=HEADERS)
    assert browser.status_code == 200
    assert "This is an MCP endpoint" in browser.text
    assert "/mcp-config.json" in browser.text
    # the real transport must still work
    assert client_post.status_code == 200
    assert '"result"' in client_post.text


def test_a_browser_origin_is_accepted(monkeypatch):
    """ChatGPT's connector sends an Origin header. The SDK rejects any origin it
    does not recognise with 403, which is why the server passed every local test
    and still failed to connect from ChatGPT."""
    app = _app(monkeypatch, COC_ALLOWED_HOSTS="chain-of-command-sandy.vercel.app")
    with TestClient(app) as client:
        response = client.post(
            "/mcp",
            json=INITIALIZE,
            headers={
                **HEADERS,
                "Host": "chain-of-command-sandy.vercel.app",
                "Origin": "https://chatgpt.com",
            },
        )
    assert response.status_code == 200, response.text
    assert '"result"' in response.text


def test_cors_preflight_is_answered(monkeypatch):
    """A browser client sends OPTIONS before the POST. A 405 stops it dead."""
    app = _app(monkeypatch, COC_ALLOWED_HOSTS="chain-of-command-sandy.vercel.app")
    with TestClient(app) as client:
        response = client.options(
            "/mcp",
            headers={
                "Host": "chain-of-command-sandy.vercel.app",
                "Origin": "https://chatgpt.com",
                "Access-Control-Request-Method": "POST",
            },
        )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "*"
