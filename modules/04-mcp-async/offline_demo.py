"""Part A (no LLM, no API key, no cost): measure how long the CALLER is blocked.

Calls the local MCP server tools directly through the Strands MCP client and times them:
a synchronous 15 s tool versus the async handle pattern (start_long_job + check_job_status).

    python offline_demo.py

Why this matters for tokens: while a tool blocks, the agent loop stalls; when it times out the agent
retries and re-sends the whole conversation. An immediate handle lets the agent do other work or stop.
"""

import sys
import time
import uuid
from datetime import timedelta

from mcp import StdioServerParameters, stdio_client
from strands.tools.mcp import MCPClient


def call(client, name, **args):
    t0 = time.perf_counter()
    result = client.call_tool_sync(str(uuid.uuid4()), name, args, read_timeout_seconds=timedelta(seconds=30))
    text = "".join(c.get("text", "") for c in result["content"])
    return text, time.perf_counter() - t0


def main():
    client = MCPClient(lambda: stdio_client(StdioServerParameters(command=sys.executable, args=["mcp_server.py"])))
    with client:
        text, dt = call(client, "slow_api", query="report")
        print(f"synchronous slow_api       : blocked {dt:5.1f}s -> {text}")

        text, dt = call(client, "start_long_job", task="report")
        print(f"async start_long_job       : returned in {dt:5.2f}s -> {text}")
        job_id = text.split(":")[1].split()[0]
        t0 = time.perf_counter()
        while True:
            text, _ = call(client, "check_job_status", job_id=job_id)
            if text.startswith("COMPLETED"):
                break
            time.sleep(2)
        print(f"async job finished after   : {time.perf_counter() - t0:5.1f}s of polling -> {text}")


if __name__ == "__main__":
    main()
