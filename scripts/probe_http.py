"""Drive the HTTP MCP endpoint with the official client.

This is the exact path a judge takes: connect to a public URL over Streamable
HTTP, list tools, run a task, poll it, read the result and the trace.

Usage:
    python scripts/probe_http.py https://your-app.example.com/mcp
"""

import asyncio
import json
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080/mcp"


async def main() -> int:
    print(f"connecting to {URL}")
    async with streamable_http_client(URL) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print("initialized")

            tools = await session.list_tools()
            names = sorted(t.name for t in tools.tools)
            print(f"tools ({len(names)}): {names}")

            required = {
                "run_task", "get_task_status", "get_task_result",
                "get_task_trace", "run_single_agent",
            }
            missing = required - set(names)
            if missing:
                print(f"FAIL missing tools: {missing}")
                return 1

            started = await session.call_tool(
                "run_task", {"prompt": "What is a bloom filter?"}
            )
            payload = json.loads(started.content[0].text)
            task_id = payload["task_id"]
            print(f"task: {task_id} profile={payload['profile']}")

            state = {"status": "unknown"}
            for _ in range(300):
                st = await session.call_tool("get_task_status", {"task_id": task_id})
                state = json.loads(st.content[0].text)
                if state["status"] in ("completed", "failed"):
                    break
                await asyncio.sleep(0.5)

            print(f"status: {state['status']} claims={state.get('claims_accepted')}")

            result = await session.call_tool("get_task_result", {"task_id": task_id})
            body = json.loads(result.content[0].text)
            print(f"answer: {body['answer'][:200]}")

            trace = await session.call_tool("get_task_trace", {"task_id": task_id})
            tr = json.loads(trace.content[0].text)
            print(f"agents in trace: {len(tr['agents'])}")

            base = await session.call_tool(
                "run_single_agent", {"prompt": "What is a bloom filter?"}
            )
            b = json.loads(base.content[0].text)
            print(f"baseline: {b['status']} answer_len={len(b['answer'])}")

            print("\nPASS")
            return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
