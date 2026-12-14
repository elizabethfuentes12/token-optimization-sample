# Module 04: Async handles for slow MCP tools

**Time: 20 minutes** (5 min idea, 5 min Part A offline, 10 min live agent)

## Prerequisites (audience: some experience)

`asyncio` and the idea of a stdio MCP server. You should be able to read `mcp_server.py` without a walkthrough. Everything here, including `offline_demo.py`, needs `pip install -r requirements.txt` (`mcp_server.py` imports `mcp`, the live part needs `strands-agents`). Part A needs no API key; Part B needs `OPENAI_API_KEY`. Open models: see [docs/open-models.md](../../docs/open-models.md).

## The claim

A job handle (`start_long_job` + `check_job_status`) gives the agent **a response in about 2 seconds instead of one open call**, and the server moves every job to a **terminal state** (`COMPLETED`, `FAILED` or `TIMED_OUT`), so the outcome is not left to a hung call. It does **not** make the result arrive sooner, and it **costs tokens**, because each poll is a model turn. `wait_seconds` cuts the polls and therefore the tokens.

Background: [Resilient AI Agents With MCP](https://octopus.com/blog/mcp-timeout-retry); [424 on a remote MCP timeout](https://community.openai.com/t/call-remote-mcp-server-tool-timed-out-resulting-in-error-424/1364167) (that error comes from OpenAI's hosted remote MCP integration; this module runs a local stdio server, which has no such limit); MCP also defines [Tasks](https://modelcontextprotocol.io/extensions/tasks/overview), which this module does not use.

## Run it

| Step | Command | Needs a model? |
|------|---------|----------------|
| A. State machine and polling cost, scripted poller on the real server code (about 40 s) | `python offline_demo.py` | No |
| B. gpt-4o-mini, 3 scenarios x 3 variants, N=3, writes a JSON record (about 8 min) | `test_mcp_timeout.ipynb`, or `python test_mcp_timeout.py --runs 3 --save` | Yes |

## Tools

| Tool | Behavior |
|------|----------|
| `fast_api`, `slow_api` (15 s), `failing_api` (error after 5 s), `unresponsive_api` (never answers) | Synchronous: the caller is blocked |
| `start_long_job(task, scenario)` | Returns a job id at once. `scenario` is `ok` (about 10 s), `fail` (error after 5 s) or `hang` (never finishes) |
| `check_job_status(job_id, wait_seconds)` | `PROCESSING`, `COMPLETED`, `FAILED` or `TIMED_OUT`. `wait_seconds` (0 to 10) waits inside the call. A job still processing after 30 s becomes `TIMED_OUT` (`_sweep_expired`). Finished jobs stay readable, so a second check returns the same answer |

Results carry a number derived from the task (`result_rows`), so an answer that contains it came from the tool.

## Measured: gpt-4o-mini, temperature 0, N=3 per row

Record: `docs/validation-results/module04_mcp-async_gpt-4o-mini_20261213T225741Z.json`. Seconds are wall time; tokens are MEASURED (provider usage). "To result" is when the agent finished: for the handle variants it includes polling until a terminal state and reporting it. Correct = the final answer contains the job's result (`ok`) or reports the failure or timeout, backed by the server's `FAILED` or `TIMED_OUT` when a handle was used (`fail`, `hang`). It is a wording heuristic; the answers are in the JSON.

| Scenario | Variant | To handle (s) | To result (s) | Polls | Tokens (mean, min to max) | Correct |
|---|---|---|---|---|---|---|
| ok | sync `slow_api` (15 s) | - | 18.1 | 0 | 861 | 3/3 |
| ok | async, `wait_seconds=0` | 2.1 | 13.6 | 11.3 | 10,387 (9,862 to 11,269) | 3/3 |
| ok | async, `wait_seconds=10` | 2.0 | 13.2 | 1 | 1,529 (1,527 to 1,533) | 3/3 |
| fail | sync `failing_api` | - | 8.1 | 0 | 868 | 3/3 |
| fail | async, `wait_seconds=0` | 2.2 | 8.8 | 6 | 5,135 (5,123 to 5,158) | 3/3 |
| fail | async, `wait_seconds=10` | 2.1 | 8.5 | 1 | 1,524 (1,515 to 1,536) | 3/3 |
| hang | sync `unresponsive_api`, 20 s caller timeout | - | 23.1 | 0 | 870 | 3/3 |
| hang | async, `wait_seconds=0` | 2.1 | 18.6 | 15.7 | 16,221 (15,634 to 16,591) | **0/3** |
| hang | async, `wait_seconds=10` | 2.1 | 33.5 | 7 (3 to 15) | 3,265 (2,788 to 4,196) | 3/3 |

What it shows, and what it does not:

- **Time to the first response** is about 2 s with a handle. **Time to the result** is not a handle benefit: the `ok` job takes 10 s on the server, and the sync tool takes 15 s, so the handle rows finish earlier only because this job is shorter than `slow_api`. The agent still waits for the job.
- **The handle costs tokens.** Even with `wait_seconds=10` the `ok` run used about 1.8x the tokens of the blocking call (1,529 vs 861), and `hang` about 3.8x. With `wait_seconds=0` it used 5.9x to 18.6x. `wait_seconds=10` used 3.4x to 6.8x fewer tokens than `wait_seconds=0` in the three scenarios.
- **The terminal state is deterministic on the server; seeing it is up to the agent.** With `wait_seconds=0` the agent polled about 16 times in 18 s, then stopped and wrote that the job was still processing, in 3 of 3 `hang` runs. It never saw `TIMED_OUT`, so those runs are scored incorrect. With `wait_seconds=10` all 3 saw it. A caller timeout on the blocking tool was simpler and cheaper for the single unresponsive call (870 tokens, 23 s).
- `polls` counts `check_job_status` calls. A model can issue several in one turn: one `hang`/`wait_seconds=10` run made 15 polls (all with `wait_seconds=10`) in 33 s.
- Not tested: the 424 error itself (it is specific to OpenAI's hosted MCP), concurrent jobs, or other models.
- The earlier `qwen2.5:3b` record (`mcp-async-blocking-vs-handle_qwen2.5_3b_*.json`) scored `correct` with a looser check; use this record for the correctness claim.

## Exercises

1. **Poll budget.** From the job time, the model turn time and `wait_seconds`, derive how many polls an agent needs and check it against the Part A table. Solution: `solutions/04_poll_budget.py`.
2. **Timeout wrapper.** Wrap a call that never returns in a caller-side timeout that returns a clear `TIMED_OUT`. Solution: `solutions/04_timeout_wrapper.py`.
3. Stretch: add cancellation and age-based expiry of finished jobs to `mcp_server.py`, and test a client that polls too fast.

## Tests

`python -m pytest -q tests/test_m04_helpers.py tests/test_m04_server.py tests/test_m04_solutions.py tests/test_harness_fixes.py` (the server tests call the tools in-process with short timings; no model).

## Deep dive and original results

[DEEP_DIVE.md](DEEP_DIVE.md), copied from [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws) (02-mcp-timeout-demo). Its numbers are the author's earlier run, not reproduced here.
