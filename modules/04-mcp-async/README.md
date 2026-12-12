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

## Run the live part on the smallest model

The tutorial is about the harness, not the model, so the live parts are written for the smallest model that did the job in our runs. Download it once (with [Ollama](https://ollama.com)):

```bash
ollama pull qwen2.5:3b        # 1.9 GB download
printf 'LLM_PROVIDER=ollama\nLLM_MODEL=qwen2.5:3b\n' > .env
python scripts/check_setup.py --live
```

Memory measured on our CPU sandbox: the model runner used about 2.3 GB resident at Ollama's default 4096-token context and about 3.3 GB at 32768. Optional second model to compare sizes: `ollama pull qwen2.5:7b` (4.7 GB). Details: [docs/open-models.md](../../docs/open-models.md#smallest-model-download-and-context-size).

## What the handle pattern buys (and what it does not)

Measured on `qwen2.5:3b`, N=3 per variant: the blocking tool held the agent for 15.0 s of tool time and used 965 tokens per run (3/3 correct). The handle pattern returned in 0.01 s but the agent then polled, so it used 4,366 / 4,320 / 4,376 tokens (about 4.5x MORE; 2/3 scored correct, the miss being a strict string check). **The handle pattern saves blocking time, not tokens.** Use it so a slow tool does not trigger a timeout and a retry, and budget for the polling. `check_job_status` keeps a completed job, so asking twice returns the same result.

## Exercise

Write a client-side timeout wrapper around `call_tool_sync` in `offline_demo.py` (hint: `read_timeout_seconds`) and observe what `unresponsive_api` does with and without it.

## Deep dive and original results

[DEEP_DIVE.md](DEEP_DIVE.md), copied from [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws) (02-mcp-timeout-demo).

## Stretch exercise (for fast finishers)

Add job expiry and cancellation to the handle pattern, and make `check_job_status` safe to poll from many agents. Test a client that polls too fast.
