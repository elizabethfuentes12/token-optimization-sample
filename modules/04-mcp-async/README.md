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
| B. Exploratory: gpt-4o-mini, 3 scenarios x 3 variants, N=3, writes a JSON record (about 8 min) | `test_mcp_timeout.ipynb`, or `python test_mcp_timeout.py --runs 3 --save` | Yes |
| Evaluation: 3 scenarios x 3 variants x 10 seeds x 2 reps, about 840,000 tokens, about 51 min, sequential | `python eval_mcp_async.py --seeds 101-110 --reps 2` (the notebook only loads the saved record) | Yes |

## Files added for the evaluation

`eval_mcp_async.py` (runner, summary, `--summarize`), `test_mcp_timeout.py` (`run_once(..., seed=)` grades against the seeded payload), `../../src/token_lab/m04_helpers.py` (`task_for_seed`, `expected_rows`, `grade_trial`).

## Tools

| Tool | Behavior |
|------|----------|
| `fast_api`, `slow_api` (15 s), `failing_api` (error after 5 s), `unresponsive_api` (never answers) | Synchronous: the caller is blocked |
| `start_long_job(task, scenario)` | Returns a job id at once. `scenario` is `ok` (about 10 s), `fail` (error after 5 s) or `hang` (never finishes) |
| `check_job_status(job_id, wait_seconds)` | `PROCESSING`, `COMPLETED`, `FAILED` or `TIMED_OUT`. `wait_seconds` (0 to 10) waits inside the call. A job still processing after 30 s becomes `TIMED_OUT` (`_sweep_expired`). Finished jobs stay readable, so a second check returns the same answer |

Results carry a number derived from the task (`result_rows`), so an answer that contains it came from the tool.

## What the measurements show

Record: `docs/validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T004725Z.json`. Model `gpt-4o-mini` (OpenAI), temperature 0, strands-agents 1.69.0, mcp 1.30.0, 2026-12-14. Design under [docs/evaluation-standard.md](../../docs/evaluation-standard.md): 3 scenarios (`ok`, `fail`, `hang`) x 3 variants x payload seeds 101 to 110 x 2 repetitions = **20 trials per scenario and variant, 60 per variant**, all variants on the identical (scenario, seed, rep) trials. Each seed is a different task text (`customer records batch <seed>`), so the expected row count differs per seed and is computed in Python (`token_lab.m04_helpers.expected_rows`, checked against the server's formula by a test). Tokens are MEASURED (provider usage). Times are wall-clock seconds.

- **Correct**, graded by code (`token_lab.m04_helpers.grade_trial`): `ok` = the answer contains the expected row count and the tool returned that count; `fail` / `hang` = the answer reports the failure or timeout without claiming success, and the claim is backed by the server's last state (`FAILED` / `TIMED_OUT`) for the handle variants, or by an errored tool call (the caller's 20 s timeout counts) for the blocking variant. The wording check is still a heuristic; every answer is in the record.
- **To handle** = seconds until `start_long_job` returned (handle variants only). **To result** = seconds until the agent finished: for the handle variants this includes polling until it saw a terminal state or gave up. **Polls** = `check_job_status` calls.
- Trials ran **strictly one at a time** (no parallelism), so the timings are not distorted by the run itself.

| Scenario | Variant | Correct k/n (95% Wilson) | Tokens median (IQR) [min-max] | To handle s median (IQR) | To result s median (IQR) | Polls median (IQR) | Errors |
|---|---|---|---|---|---|---|---|
| ok | sync (blocking tool) | 20/20 (0.84-1.00) | 881 (880-882) [879-883] | - | 18.2 (18.2-18.4) | 0 (0-0) | 0 |
| ok | async, wait_seconds=0 | 20/20 (0.84-1.00) | 10,452 (10,206-11,452) [8,346-12,034] | 2.2 (2.1-2.3) | 13.9 (13.6-14.2) | 11 (11-12) | 0 |
| ok | async, wait_seconds=10 | 20/20 (0.84-1.00) | 1,556 (1,552-1,558) [1,542-1,563] | 2.1 (2.1-2.2) | 13.6 (13.4-13.7) | 1 (1-1) | 0 |
| fail | sync (blocking tool) | 20/20 (0.84-1.00) | 868 (868-868) [868-872] | - | 8.1 (8.1-8.2) | 0 (0-0) | 0 |
| fail | async, wait_seconds=0 | 20/20 (0.84-1.00) | 5,220 (5,143-5,297) [4,389-6,213] | 2.2 (2.1-2.4) | 8.6 (8.4-8.9) | 6 (6-6.25) | 0 |
| fail | async, wait_seconds=10 | 20/20 (0.84-1.00) | 1,548 (1,541-1,557) [1,533-1,639] | 2.2 (2.1-2.3) | 8.4 (8.3-8.6) | 1 (1-1) | 0 |
| hang | sync (blocking tool) | 20/20 (0.84-1.00) | 870 (870-871) [870-871] | - | 23.1 (23.0-23.2) | 0 (0-0) | 0 |
| hang | async, wait_seconds=0 | 1/20 (0.01-0.24) | 16,700 (15,176-17,822) [9,960-52,568] | 2.2 (2.0-2.4) | 18.6 (18.3-18.8) | 16 (15.75-17) | 0 |
| hang | async, wait_seconds=10 | 20/20 (0.84-1.00) | 2,861 (2,842-2,890) [2,818-2,904] | 2.1 (2.1-2.2) | 33.5 (33.3-33.6) | 3 (3-3) | 0 |
| overall | sync (blocking tool) | 60/60 (0.94-1.00) | 871 (868-879) [868-883] | - | 18.2 (8.2-23.0) | 0 (0-0) | 0 |
| overall | async, wait_seconds=0 | 41/60 (0.56-0.79) | 10,282 (5,297-15,171) [4,389-52,568] | 2.2 (2.1-2.3) | 13.8 (8.9-18.2) | 11 (6.75-15.25) | 0 |
| overall | async, wait_seconds=10 | 60/60 (0.94-1.00) | 1,558 (1,552-2,842) [1,533-2,904] | 2.1 (2.1-2.2) | 13.6 (8.6-33.2) | 1 (1-3) | 0 |

| Scenario | Comparison (a -> b) | Pairs | Correct: both / only a / only b / neither | Correct diff (95% CI) | Token ratio median (95% CI) | Time-to-result ratio median (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|
| ok | sync->async_wait0 | 20 | 20 / 0 / 0 / 0 | +0.00 (+0.00, +0.00) | 11.86 (11.61, 12.98) | 0.77 (0.74, 0.77) | no detectable change in correctness; more tokens |
| ok | sync->async_wait10 | 20 | 20 / 0 / 0 / 0 | +0.00 (+0.00, +0.00) | 1.77 (1.76, 1.77) | 0.74 (0.73, 0.75) | no detectable change in correctness; more tokens |
| ok | async_wait0->async_wait10 | 20 | 20 / 0 / 0 / 0 | +0.00 (+0.00, +0.00) | 0.15 (0.14, 0.15) | 0.98 (0.96, 0.99) | no detectable change in correctness; fewer tokens |
| fail | sync->async_wait0 | 20 | 20 / 0 / 0 / 0 | +0.00 (+0.00, +0.00) | 6.01 (5.93, 6.07) | 1.06 (1.04, 1.10) | no detectable change in correctness; more tokens |
| fail | sync->async_wait10 | 20 | 20 / 0 / 0 / 0 | +0.00 (+0.00, +0.00) | 1.78 (1.78, 1.79) | 1.03 (1.02, 1.05) | no detectable change in correctness; more tokens |
| fail | async_wait0->async_wait10 | 20 | 20 / 0 / 0 / 0 | +0.00 (+0.00, +0.00) | 0.30 (0.29, 0.30) | 0.98 (0.95, 0.99) | no detectable change in correctness; fewer tokens |
| hang | sync->async_wait0 | 20 | 1 / 19 / 0 / 0 | -0.95 (-1.00, -0.85) | 19.19 (18.12, 20.21) | 0.80 (0.79, 0.81) | less correct (interval below 0); more tokens |
| hang | sync->async_wait10 | 20 | 20 / 0 / 0 / 0 | +0.00 (+0.00, +0.00) | 3.29 (3.27, 3.32) | 1.45 (1.44, 1.45) | no detectable change in correctness; more tokens |
| hang | async_wait0->async_wait10 | 20 | 1 / 0 / 19 / 0 | +0.95 (+0.85, +1.00) | 0.17 (0.16, 0.18) | 1.82 (1.78, 1.84) | more correct (interval above 0); fewer tokens |
| overall | sync->async_wait0 | 60 | 41 / 19 / 0 / 0 | -0.32 (-0.43, -0.20) | 11.67 (11.42, 12.98) | 0.80 (0.79, 0.83) | less correct (interval below 0); more tokens |
| overall | sync->async_wait10 | 60 | 60 / 0 / 0 / 0 | +0.00 (+0.00, +0.00) | 1.78 (1.77, 1.80) | 1.03 (1.00, 1.07) | no detectable change in correctness; more tokens |
| overall | async_wait0->async_wait10 | 60 | 41 / 0 / 19 / 0 | +0.32 (+0.20, +0.43) | 0.17 (0.16, 0.24) | 1.00 (0.98, 1.03) | more correct (interval above 0); fewer tokens |

How to read it (every statement follows the verdicts above):

- **Time to the first response is about 2 s with a handle** (median 2.1 to 2.2 s in every scenario). The blocking tool has no earlier response: the caller waits for the result.
- **Time to the result is not a benefit of the handle.** In `ok` the handle rows finished faster (ratio 0.74 to 0.77, intervals below 1) only because the job takes 10 s and `slow_api` takes 15 s. In `fail` the handle rows were slightly slower (ratio 1.03 to 1.06). In `hang` the sync row stops at the 20 s caller timeout; `wait_seconds=10` took 1.45x longer (33.5 s, the server's 30 s timeout plus reporting).
- **The handle costs tokens, in every scenario.** `wait_seconds=10` used more tokens than the blocking call: 1.77x in `ok`, 1.78x in `fail`, 3.29x in `hang` (intervals above 1). `wait_seconds=0` used 11.86x, 6.01x and 19.19x. `wait_seconds=10` used fewer tokens than `wait_seconds=0` (ratios 0.15, 0.30 and 0.17, intervals below 1).
- **`wait_seconds=0` fails the `hang` scenario**: 1/20 correct (Wilson 0.01 to 0.24). The agent polled a median of 16 times in 18.6 s, then wrote that the job was still processing, before the server's 30 s timeout; in 19 of 20 trials it never saw `TIMED_OUT`. Versus `wait_seconds=10` the difference is +0.95 correct (interval +0.85 to +1.00). Overall, `wait_seconds=0` was 41/60 correct and the other two variants 60/60.
- **`wait_seconds=10` was as correct as the blocking call** in every scenario (60/60 both; no detectable change). The server moved every job to a terminal state; whether the agent saw it depended on how long it kept polling.
- For the single unresponsive call, a caller timeout on the blocking tool was simpler and cheaper (870 tokens, 23.1 s) and equally correct.
- Caveats: the `ok` comparison sync vs async mixes two different durations (15 s tool, 10 s job), so it is not a pure test of the handle. Two repetitions per seed at temperature 0 differ only by model nondeterminism, so the intervals treat 20 trials per cell as independent and are somewhat narrow. One model, one local stdio server, one prompt. The first minutes of the run overlapped one single-trial debug call and a pytest run of mine, and other agents were working on the same machine, so absolute seconds carry some noise. Not tested: the 424 error itself (specific to OpenAI's hosted MCP), concurrent jobs, other models.

**Budget:** the evaluation used 842,420 MEASURED total tokens (180 trials) and 3,064 s (about 51 minutes) of wall time. The largest single trial was 52,568 tokens (hang, `async_wait0`, 35 polls). Cost at the time of writing is about the price of 0.84 M tokens of gpt-4o-mini; check current pricing.

Reprint without calling the model: `python eval_mcp_async.py --summarize ../../docs/validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T004725Z.json`. Run it again: `python eval_mcp_async.py --seeds 101-110 --reps 2` (about 51 minutes, sequential on purpose).

### Exploratory: earlier N=3 per row (not a rate)

These rows are small-N with one fixed task text. Do not quote them as rates; the evaluation above supersedes them.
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

`python -m pytest -q tests/test_m04_helpers.py tests/test_m04_eval.py tests/test_m04_server.py tests/test_m04_solutions.py tests/test_harness_fixes.py` (the server tests call the tools in-process with short timings; no model).

## Deep dive and original results

[DEEP_DIVE.md](DEEP_DIVE.md), copied from [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws) (02-mcp-timeout-demo). Its numbers are the author's earlier run, not reproduced here.
