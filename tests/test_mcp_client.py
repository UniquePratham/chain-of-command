"""Integration test: drive the server from a separate MCP client process.

This is the check the brief actually cares about. It starts the server as a
subprocess over stdio and talks to it with the official client, so nothing is
shared in-process.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.asyncio
async def test_external_client_can_submit_and_collect_a_task():
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "coc.cli", "serve", "--transport", "stdio"],
        cwd=str(PROJECT_ROOT),
        env={
            "COC_PROVIDER": "mock",
            "COC_PROFILE": "mock",
            "COC_PROFILES": "",
            "COC_DB": ":memory:",
            "PYTHONPATH": str(PROJECT_ROOT),
        },
    )

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            names = {t.name for t in tools.tools}
            assert "run_team_task" in names
            assert "get_run_report" in names

            started = await session.call_tool(
                "run_team_task",
                {"prompt": "Compare two caching strategies", "profile": "mock", "use_tools": False},
            )
            payload = json.loads(started.content[0].text)
            run_id = payload["run_id"]
            assert run_id

            import asyncio

            for _ in range(200):
                status = await session.call_tool("get_run_status", {"run_id": run_id})
                state = json.loads(status.content[0].text)
                if state["status"] in ("completed", "failed"):
                    break
                await asyncio.sleep(0.05)

            report = await session.call_tool("get_run_report", {"run_id": run_id})
            body = json.loads(report.content[0].text)
            assert body["status"] == "completed"
            assert body["answer"]
            assert body["claims"]
