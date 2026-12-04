#!/usr/bin/env python3
"""Check the endpoint against the behaviours different MCP clients rely on.

Every provider's client speaks the same protocol but exercises it differently.
ChatGPT sends an Origin header and a CORS preflight. Claude Desktop opens an
SSE stream and keeps it. DeepSeek and other OpenAI-compatible clients send
`Accept: application/json` only. Some send a session id, some never do.

This script asserts each behaviour directly, so a change that breaks one client
fails here rather than in front of a judge.

    python scripts/probe_clients.py
    python scripts/probe_clients.py --url http://127.0.0.1:8000/mcp
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DEFAULT_URL = "https://chain-of-command-sandy.vercel.app/mcp"

INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "probe", "version": "1"},
    },
}

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if detail else ""))


def parse(text: str) -> dict:
    for line in text.splitlines():
        if line.startswith("data: "):
            return json.loads(line[6:])
    return json.loads(text)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    args = ap.parse_args()
    url = args.url

    print(f"client behaviours against {url}\n")

    with httpx.Client(timeout=120) as c:
        # ---- 1. ChatGPT: Origin header + CORS preflight -----------------
        pre = c.options(
            url,
            headers={
                "Origin": "https://chatgpt.com",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        check(
            "CORS preflight is answered",
            pre.status_code in (200, 204),
            f"status {pre.status_code}",
        )
        check(
            "preflight allows any origin",
            pre.headers.get("access-control-allow-origin") in ("*", "https://chatgpt.com"),
            pre.headers.get("access-control-allow-origin", "missing"),
        )

        r = c.post(
            url,
            json=INIT,
            headers={
                "Accept": "application/json, text/event-stream",
                "Origin": "https://chatgpt.com",
            },
        )
        check("ChatGPT-style initialize", r.status_code == 200, f"status {r.status_code}")

        # ---- 2. DeepSeek / OpenAI-compatible: JSON only ------------------
        r = c.post(url, json=INIT, headers={"Accept": "application/json"})
        check(
            "JSON-only client (DeepSeek, OpenAI-compatible)",
            r.status_code == 200,
            f"status {r.status_code}, type {r.headers.get('content-type', '?')}",
        )

        # ---- 3. Claude Desktop: SSE only --------------------------------
        r = c.post(url, json=INIT, headers={"Accept": "text/event-stream"})
        check(
            "SSE-only client (Claude Desktop)",
            r.status_code == 200,
            f"status {r.status_code}, type {r.headers.get('content-type', '?')}",
        )

        # ---- 4. Stateless: no session id, second call works -------------
        r1 = c.post(url, json=INIT, headers={"Accept": "application/json"})
        r2 = c.post(
            url,
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            headers={"Accept": "application/json"},
        )
        tools = parse(r2.text).get("result", {}).get("tools", []) if r2.status_code == 200 else []
        check(
            "stateless: tools/list without a session id",
            len(tools) >= 19,
            f"{len(tools)} tools",
        )

        # ---- 5. Session id, if the server issues one --------------------
        sid = r1.headers.get("mcp-session-id")
        if sid:
            r3 = c.post(
                url,
                json={"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {}},
                headers={"Accept": "application/json", "Mcp-Session-Id": sid},
            )
            check("session id is honoured", r3.status_code == 200, f"status {r3.status_code}")
        else:
            check("session id is not required", True, "server is stateless")

        # ---- 6. Every protocol version negotiates -----------------------
        for v in ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"]:
            body = json.loads(json.dumps(INIT))
            body["params"]["protocolVersion"] = v
            r = c.post(url, json=body, headers={"Accept": "application/json"})
            got = parse(r.text).get("result", {}).get("protocolVersion") if r.status_code == 200 else None
            check(f"protocol {v}", got == v, f"negotiated {got}")

        # ---- 7. The one-call tool returns a usable answer ---------------
        r = c.post(
            url,
            json={
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "ask", "arguments": {"prompt": "What is a Bloom filter?"}},
            },
            headers={"Accept": "application/json"},
        )
        payload = {}
        if r.status_code == 200:
            payload = json.loads(parse(r.text)["result"]["content"][0]["text"])
        check(
            "ask returns an answer in one call",
            bool(payload.get("answer")),
            f"{len(payload.get('answer', ''))} chars",
        )
        check(
            "the answer carries its claims",
            bool(payload.get("claims")),
            f"{len(payload.get('claims') or [])} claims",
        )
        check(
            "each claim carries its evidence",
            bool(payload.get("claims") and payload["claims"][0].get("evidence")),
        )

        # ---- 8. Errors are clear, not silent ----------------------------
        r = c.post(
            url,
            json={
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "ask", "arguments": {"prompt": ""}},
            },
            headers={"Accept": "application/json"},
        )
        body = parse(r.text) if r.status_code == 200 else {}
        is_error = bool(body.get("result", {}).get("isError")) or "error" in body
        check("an empty prompt returns a clear error", is_error, f"status {r.status_code}")

        # ---- 9. A browser GET explains itself --------------------------
        r = c.get(url, headers={"Accept": "text/html"})
        check(
            "browser GET on /mcp explains instead of hanging",
            r.status_code == 200 and "MCP endpoint" in r.text,
            f"status {r.status_code}",
        )

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\n{passed}/{total} client behaviours passed")
    if passed < total:
        print("\nFAILED:")
        for name, ok, detail in results:
            if not ok:
                print(f"  - {name}: {detail}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
