"""Solution, module 04 exercise 2: a caller-side timeout around a call that may never return.

Without a timeout an unresponsive tool holds the caller for as long as it likes. With one, the caller gets a
clear TIMED_OUT result it can report. (With a Strands MCP tool the same idea is MCPAgentTool(..., timeout=...)).
"""

import asyncio


async def call_with_timeout(coro, seconds: float) -> str:
    try:
        return await asyncio.wait_for(coro, timeout=seconds)
    except asyncio.TimeoutError:
        return f"TIMED_OUT: no answer after {seconds}s"
