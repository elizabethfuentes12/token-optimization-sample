# Module 04: Do not block the agent on slow MCP tools

**Time: 20 minutes** (5 min idea, 5 min offline timing, 10 min live agent)

## Prerequisites (advanced audience)

`asyncio` and the idea of a stdio MCP server. You should be able to read `mcp_server.py` without a walkthrough.

## The problem

An MCP tool that takes longer than a few seconds can leave the agent waiting, trigger a timeout (reports of HTTP 424 errors exist in the [OpenAI community forum](https://community.openai.com/t/call-remote-mcp-server-tool-timed-out-resulting-in-error-424/1364167)), and lead to a retry that re-sends the conversation.

## The fix: async handle pattern

Return a job id immediately (`start_long_job`), let the agent poll (`check_job_status`). Background: [Resilient AI Agents With MCP](https://octopus.com/blog/resilient-ai-agents-with-mcp).

## Run it

| Step | Command | Needs a model? |
|------|---------|----------------|
| A. Time a blocking tool vs the handle pattern | `python offline_demo.py` (about 30 s) | No |
| B. Agent behavior with all four scenarios | `test_mcp_timeout.ipynb` | Yes |

`mcp_server.py` is a local stdio MCP server. No network is used.

## Tools used

| Tool | What it does | Key behavior |
|------|--------------|--------------|
| `fast_api` | Responds after 1 s | Baseline |
| `slow_api` | Responds after 15 s | The caller is blocked for the whole time |
| `unresponsive_api` | Never completes | Needs a client timeout or the agent hangs |
| `failing_api` | Raises a 424-style error after 5 s | Tests how the agent handles failure |
| `start_long_job` / `check_job_status` | Return a handle, then poll | Immediate response, result later |

## Exercise

Write a client-side timeout wrapper around `call_tool_sync` in `offline_demo.py` (hint: `read_timeout_seconds`) and observe what `unresponsive_api` does with and without it.

## Deep dive and original results

[DEEP_DIVE.md](DEEP_DIVE.md), copied from [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws) (02-mcp-timeout-demo).

## Stretch exercise (for fast finishers)

Add job expiry and cancellation to the handle pattern, and make `check_job_status` safe to poll from many agents. Test a client that polls too fast.
