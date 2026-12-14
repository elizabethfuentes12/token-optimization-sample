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
| Evaluation: ok, fail, hang x 3 variants + 2 extra hang conditions x 2 variants, 12 seeds, 156 trials, about 1.8 M tokens, about 54 min, sequential | `python eval_mcp_async.py --seeds 301-312 --reps 1` (the notebook only loads the saved record) | Yes |

## Files added for the evaluation

`eval_mcp_async.py` (runner, summary, `--summarize`), `test_mcp_timeout.py` (`run_once(..., seed=)` grades against the seeded payload; the server's outcome is set by the harness, not by the model), `../../src/token_lab/m04_helpers.py` (`task_for_seed`, `expected_rows`, `grade_trial`, `last_processing_age`).

## Tools

| Tool | Behavior |
|------|----------|
| `fast_api`, `slow_api` (15 s), `failing_api` (error after 5 s), `unresponsive_api` (never answers) | Synchronous demos from the source repo. The agent in the evaluation does not use them |
| `run_job_blocking(task)` | One call, open until the job ends: result after about 10 s, an error after 5 s, or no answer (the caller's 20 s timeout ends it). The blocking variant of the evaluation |
| `start_long_job(task)` | Returns a job id at once. **No scenario argument**: the server decides whether the job finishes in about 10 s (`ok`), fails after 5 s (`fail`) or never finishes (`hang`) |
| `check_job_status(job_id, wait_seconds)` | `PROCESSING`, `COMPLETED`, `FAILED` or `TIMED_OUT`. `wait_seconds` (0 to 10) waits inside the call. A job still processing after the server timeout (30 s by default, `JOB_TIMEOUT_SECONDS`) becomes `TIMED_OUT` (`_sweep_expired`). Finished jobs stay readable, so a second check returns the same answer. With `PROCESSING_HINT=1`, a `PROCESSING` answer also states the deadline |

The outcome is the server's choice: `pick_scenario` reads `JOB_SCENARIO` from the server's environment (the evaluation harness sets it per trial; the model cannot see it) or, if unset, derives it from the task text. An earlier version had `start_long_job(task, scenario)` and the model passed `scenario='hang'` itself, so it knew the answer.

Results carry a number derived from the task (`result_rows`), so an answer that contains it came from the tool.

## What the measurements show

Record: `docs/validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json` (supersedes `..._eval_20261214T004725Z.json`, see "Why the first evaluation was replaced"). Model `gpt-4o-mini` (OpenAI), temperature 0, strands-agents 1.69.0, mcp 1.30.0, 2026-12-14. Design under [docs/evaluation-standard.md](../../docs/evaluation-standard.md): **12 payload seeds** (301 to 312) x 1 repetition per scenario and variant, all variants on the identical (scenario, seed) trials. **The unit of independence is the seed**; intervals resample whole seeds and "Seeds" is n_independent. Each seed is a different task text (`customer records batch <seed>`), so the expected row count differs per seed and is computed in Python (`token_lab.m04_helpers.expected_rows`). Tokens are MEASURED (provider usage). Times are wall-clock seconds.

- **The agent is not told the scenario.** The server picks `ok`, `fail` or `hang` for each trial (set by the harness in its environment). The prompts and tool texts do not name it, and the blocking variant uses one tool, `run_job_blocking`, for all three outcomes.
- **Headline = one scenario at a time.** The pooled block at the end is secondary: its numbers depend on the scenario mix (one third each by construction) and its McNemar p treats the three scenario trials of a seed as independent.
- **Correct**, graded by code (`token_lab.m04_helpers.grade_trial`): `ok` = the answer contains the expected row count and the tool returned that count; `fail` / `hang` = the answer reports the failure or timeout without claiming success, backed by the server's last state (`FAILED` / `TIMED_OUT`) for the handle variants, or by an errored tool call (the caller's 20 s timeout counts) for the blocking variant. The wording check is a heuristic; every answer is in the record.
- **To handle** = seconds until `start_long_job` returned. **To result** = seconds until the agent finished. **Polls** = `check_job_status` calls. **Stopped without a terminal state** = handle trials where the agent never saw `COMPLETED`, `FAILED` or `TIMED_OUT`; **job age at stop** = the age the server last reported in a `PROCESSING` answer.
- Trials ran **strictly one at a time**. Absolute token counts are not comparable with the superseded record: the agent now sees only the tools of its variant (before, all eight tool schemas), and the `ok` job takes 10 s in both variants (before, the blocking tool took 15 s).

Headline, per scenario:

| Scenario | Variant | Seeds | Correct k/n (95% Wilson) | Tokens median (IQR) [min-max] | To handle s median (IQR) | To result s median (IQR) | Polls median (IQR) | Stopped without a terminal state | Job age at stop s median (IQR) | Errors |
|---|---|---|---|---|---|---|---|---|---|---|
| ok | sync (blocking tool) | 12 | 12/12 (0.76-1.00) | 298 (298-299) [297-303] | - | 13.0 (12.9-13.2) | 0 (0-0) | - | - | 0 |
| ok | async, wait_seconds=0 | 12 | 12/12 (0.76-1.00) | 9,677 (9,338-10,688) [6,777-10,825] | 2.1 (1.9-2.3) | 13.8 (13.6-14.1) | 13.5 (13-14) | 0/12 | - | 0 |
| ok | async, wait_seconds=10 | 12 | 12/12 (0.76-1.00) | 950 (943-1,047) [939-1,076] | 2.0 (1.9-2.3) | 13.2 (13.1-13.7) | 1 (1-2) | 0/12 | - | 0 |
| fail | sync (blocking tool) | 12 | 12/12 (0.76-1.00) | 297 (297-299) [297-299] | - | 8.0 (7.8-8.6) | 0 (0-0) | - | - | 0 |
| fail | async, wait_seconds=0 | 12 | 12/12 (0.76-1.00) | 4,297 (4,088-4,947) [3,539-5,100] | 2.0 (1.9-2.5) | 8.7 (8.2-9.1) | 7 (6.75-8) | 0/12 | - | 0 |
| fail | async, wait_seconds=10 | 12 | 12/12 (0.76-1.00) | 937 (934-945) [926-1,033] | 2.0 (1.9-2.2) | 8.2 (8.2-8.5) | 1 (1-1) | 0/12 | - | 0 |
| hang (server timeout 30 s) | sync (blocking tool) | 12 | 12/12 (0.76-1.00) | 304 (304-304) [304-304] | - | 22.9 (22.8-23.2) | 0 (0-0) | - | - | 0 |
| hang (server timeout 30 s) | async, wait_seconds=0 | 12 | 12/12 (0.76-1.00) | 48,372 (47,059-50,064) [45,061-52,631] | 1.9 (1.9-2.2) | 33.5 (33.4-33.9) | 36.5 (36-37.25) | 0/12 | - | 0 |
| hang (server timeout 30 s) | async, wait_seconds=10 | 12 | 12/12 (0.76-1.00) | 2,071 (1,832-2,314) [1,822-3,242] | 2.0 (1.9-2.2) | 33.1 (33.0-33.4) | 4.5 (3-6) | 0/12 | - | 0 |

| Scenario | Comparison (a -> b) | Seeds | Correct: both / only a / only b / neither | McNemar exact p | Correct diff (cluster 95% CI) | Token ratio, sum (cluster 95% CI) | Time-to-result ratio, median (cluster 95% CI) | Verdict |
|---|---|---|---|---|---|---|---|---|
| ok | sync->async_wait0 | 12 | 12 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 32.15 (29.82, 34.22) | 1.04 (1.03, 1.07) | no detectable change in correctness; more tokens |
| ok | sync->async_wait10 | 12 | 12 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 3.30 (3.21, 3.40) | 1.01 (1.00, 1.03) | no detectable change in correctness; more tokens |
| ok | async_wait0->async_wait10 | 12 | 12 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 0.10 (0.10, 0.11) | 0.96 (0.93, 0.99) | no detectable change in correctness; fewer tokens |
| fail | sync->async_wait0 | 12 | 12 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 14.63 (13.61, 15.66) | 1.05 (1.02, 1.10) | no detectable change in correctness; more tokens |
| fail | sync->async_wait10 | 12 | 12 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 3.19 (3.14, 3.27) | 1.04 (1.00, 1.07) | no detectable change in correctness; more tokens |
| fail | async_wait0->async_wait10 | 12 | 12 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 0.22 (0.20, 0.24) | 0.98 (0.95, 1.01) | no detectable change in correctness; fewer tokens |
| hang (server timeout 30 s) | sync->async_wait0 | 12 | 12 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 160.16 (155.80, 164.55) | 1.46 (1.43, 1.47) | no detectable change in correctness; more tokens |
| hang (server timeout 30 s) | sync->async_wait10 | 12 | 12 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 7.08 (6.42, 7.87) | 1.45 (1.43, 1.46) | no detectable change in correctness; more tokens |
| hang (server timeout 30 s) | async_wait0->async_wait10 | 12 | 12 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 0.04 (0.04, 0.05) | 0.99 (0.99, 1.01) | no detectable change in correctness; fewer tokens |

Extra hang conditions where the server's deadline is easier to reach (handle variants only: the blocking tool has no job timeout). `hang, server timeout 15 s`: the server reports `TIMED_OUT` after 15 s. `hang, PROCESSING states the 30 s deadline`: each `PROCESSING` answer says that a job still running after 30 s is reported as `TIMED_OUT`.

| Scenario | Variant | Seeds | Correct k/n (95% Wilson) | Tokens median (IQR) [min-max] | To handle s median (IQR) | To result s median (IQR) | Polls median (IQR) | Stopped without a terminal state | Job age at stop s median (IQR) | Errors |
|---|---|---|---|---|---|---|---|---|---|---|
| hang, server timeout 15 s | async, wait_seconds=0 | 12 | 12/12 (0.76-1.00) | 18,251 (16,508-18,482) [14,222-20,230] | 2.0 (1.9-2.3) | 18.6 (18.2-19.1) | 20 (18-20.25) | 0/12 | - | 0 |
| hang, server timeout 15 s | async, wait_seconds=10 | 12 | 12/12 (0.76-1.00) | 1,374 (1,361-1,622) [1,346-2,162] | 2.1 (2.0-2.5) | 18.4 (18.0-18.8) | 2 (2-4) | 0/12 | - | 0 |
| hang, PROCESSING states the 30 s deadline | async, wait_seconds=0 | 12 | 11/12 (0.65-0.99) | 64,518 (62,128-66,612) [38,950-71,250] | 2.1 (2.0-2.2) | 33.5 (33.2-34.0) | 37 (36-37.25) | 1/12 | 23 (23-23) | 0 |
| hang, PROCESSING states the 30 s deadline | async, wait_seconds=10 | 12 | 12/12 (0.76-1.00) | 2,259 (1,961-2,576) [1,937-3,199] | 2.0 (2.0-2.3) | 33.3 (33.1-33.6) | 4.5 (3-6) | 0/12 | - | 0 |

| Scenario | Comparison (a -> b) | Seeds | Correct: both / only a / only b / neither | McNemar exact p | Correct diff (cluster 95% CI) | Token ratio, sum (cluster 95% CI) | Time-to-result ratio, median (cluster 95% CI) | Verdict |
|---|---|---|---|---|---|---|---|---|
| hang, server timeout 15 s | async_wait0->async_wait10 | 12 | 12 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 0.08 (0.08, 0.09) | 0.98 (0.98, 1.00) | no detectable change in correctness; fewer tokens |
| hang, PROCESSING states the 30 s deadline | async_wait0->async_wait10 | 12 | 11 / 0 / 1 / 0 | 1.0000 | +0.08 (+0.00, +0.25) | 0.04 (0.03, 0.04) | 0.99 (0.99, 1.00) | no detectable change in correctness; fewer tokens |

Secondary, pooled over the three scenarios (depends on the mix):

| Scenario | Variant | Seeds | Correct k/n (95% Wilson) | Tokens median (IQR) [min-max] | To handle s median (IQR) | To result s median (IQR) | Polls median (IQR) | Stopped without a terminal state | Job age at stop s median (IQR) | Errors |
|---|---|---|---|---|---|---|---|---|---|---|
| pooled ok+fail+hang (secondary) | sync (blocking tool) | 12 | 36/36 (0.90-1.00) | 299 (298-304) [297-304] | - | 13.0 (8.7-22.8) | 0 (0-0) | - | - | 0 |
| pooled ok+fail+hang (secondary) | async, wait_seconds=0 | 12 | 36/36 (0.90-1.00) | 9,677 (4,947-46,689) [3,539-52,631] | 2.0 (1.9-2.3) | 13.8 (9.5-33.2) | 13.5 (8-36) | 0/36 | - | 0 |
| pooled ok+fail+hang (secondary) | async, wait_seconds=10 | 12 | 36/36 (0.90-1.00) | 1,024 (939-1,826) [926-3,242] | 2.0 (1.9-2.2) | 13.3 (8.6-33.0) | 2 (1-3) | 0/36 | - | 0 |

| Scenario | Comparison (a -> b) | Seeds | Correct: both / only a / only b / neither | McNemar exact p | Correct diff (cluster 95% CI) | Token ratio, sum (cluster 95% CI) | Time-to-result ratio, median (cluster 95% CI) | Verdict |
|---|---|---|---|---|---|---|---|---|
| pooled ok+fail+hang (secondary) | sync->async_wait0 | 12 | 36 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 69.56 (67.89, 71.08) | 1.09 (1.05, 1.10) | no detectable change in correctness; more tokens |
| pooled ok+fail+hang (secondary) | sync->async_wait10 | 12 | 36 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 4.54 (4.30, 4.83) | 1.06 (1.03, 1.07) | no detectable change in correctness; more tokens |
| pooled ok+fail+hang (secondary) | async_wait0->async_wait10 | 12 | 36 / 0 / 0 / 0 | 1.0000 | +0.00 (+0.00, +0.00) | 0.07 (0.06, 0.07) | 0.98 (0.98, 0.99) | no detectable change in correctness; fewer tokens |

How to read it (every statement follows the verdicts above; with 12 seeds a 12/12 cell has a Wilson interval of 0.76 to 1.00, so only large correctness differences are detectable):

- **Correctness: no detectable difference between any two variants in `ok`, `fail` or `hang`.** All 108 headline trials were correct (12/12 per cell), all McNemar p-values are 1.00 and every correctness interval is +0.00 to +0.00.
- **Time to the first response is about 2.0 s with a handle** (median 1.9 to 2.1 s in every scenario). The blocking tool has no earlier response.
- **Time to the result is not a benefit of the handle.** Both variants wait for the same job. In `ok` the median to result was 13.0 s (blocking), 13.2 s (`wait_seconds=10`) and 13.8 s (`wait_seconds=0`); the paired median ratios are 1.01 (interval 1.00 to 1.03) and 1.04 (1.03 to 1.07). In `fail`, 8.0 s, 8.2 s and 8.7 s. In `hang` the blocking call ended at its 20 s caller timeout (22.9 s) while the handle variants waited for the server's 30 s timeout (33.1 s and 33.5 s; ratio 1.45 and 1.46).
- **The handle costs tokens in every scenario.** Sum ratio against the blocking call with `wait_seconds=10`: 3.30 (interval 3.21 to 3.40) in `ok`, 3.19 (3.14 to 3.27) in `fail`, 7.08 (6.42 to 7.87) in `hang`. With `wait_seconds=0`: 32.15 (29.82 to 34.22), 14.63 (13.61 to 15.66) and 160.16 (155.80 to 164.55). The blocking call used about 300 tokens; `wait_seconds=0` in `hang` used a median of 48,372 tokens over 36.5 polls. `wait_seconds=10` used fewer tokens than `wait_seconds=0` in every scenario (sum ratio 0.10, 0.22 and 0.04, intervals below 1), which is why `wait_seconds` is the lever.
- **The earlier "`wait_seconds=0` fails `hang`" result did not replicate.** In the superseded record 19 of 20 `wait_seconds=0` trials ended with "still processing" after about 16 polls and 18.6 s, before the server's 30 s timeout, so they never saw `TIMED_OUT`. That record let the model pass `scenario='hang'` in its own call, so the model knew the outcome. Here, with the outcome hidden, the same variant polled a median of 36.5 times over 33.5 s and saw `TIMED_OUT` in 12/12 trials (0/12 stopped without a terminal state), the same correctness as `wait_seconds=10`. What the old result measured was the agent's patience: it stopped polling before the server's deadline. That is a property of the agent in that setup, not of the server or of `wait_seconds=0`. I did not isolate which change (hiding the scenario, or the new prompt and tool text) made the difference.
- **A reachable deadline did not change correctness either.** With the server timeout at 15 s, `wait_seconds=0` was 12/12 correct (median 20 polls, 18.6 s, 18,251 tokens). When each `PROCESSING` answer stated the 30 s deadline, `wait_seconds=0` was 11/12 (the one miss, seed 306, hit the 60-poll cap after 65 attempted polls and wrote that the job was still processing) and used a median of 64,518 tokens against 48,372 without the hint on the same seeds, with about the same number of polls (37 against 36.5): each poll cost more (about 1,750 tokens against 1,330, from the medians) and the statement did not make the agent stop earlier. The difference between `wait_seconds=0` and `wait_seconds=10` in these two conditions is not detectable (p = 1.00 in both).
- For a single unresponsive call, a caller timeout on the blocking tool was simpler and cheaper (304 tokens, 22.9 s) and equally correct (12/12).
- Caveats: one model, one local stdio server, one prompt per variant, 12 seeds of one task template per scenario. The blocking variant now uses a purpose-built tool (`run_job_blocking`), so the `ok` comparison against the handle compares the same job. The first minutes of the run overlapped another evaluation on the same machine and other agents were working on it, so absolute seconds carry some noise (the slowest handle times, 10.1 s in a `hang_hint` trial of seed 301 and 11.0 s in a `fail` trial of seed 302, come from those first minutes). Not tested: the 424 error itself (specific to OpenAI's hosted MCP), concurrent jobs, other models.

**Budget and timing:** the evaluation used 1,811,615 MEASURED total tokens (156 trials). The wall time is stored in the record (`timing.total_wall_s`): **3,249.9 s** (about 54 minutes), started 2026-12-14T02:28:00Z. The largest single trial was 71,250 tokens (`hang_hint`, `wait_seconds=0`, seed 307, 38 polls). Cost at the time of writing is about the price of 1.8 M tokens of gpt-4o-mini, most of it from the `wait_seconds=0` trials; check current pricing.

Reprint without calling the model: `python eval_mcp_async.py --summarize ../../docs/validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json`. Run it again: `python eval_mcp_async.py --seeds 301-312 --reps 1` (about 54 minutes, sequential on purpose).

### Why the first evaluation was replaced

`module04_mcp-async_gpt-4o-mini_eval_20261214T004725Z.json` is marked `superseded_by` in the JSON. An audit found: (1) the model passed `scenario='hang'` in its own tool call, so it knew the outcome; (2) the pooled numbers mixed scenarios, which made "`wait_seconds=0` less correct overall" depend on the scenario mix; (3) two repetitions of a seed at temperature 0 were counted as independent; (4) the README quoted 3,064 s while the record said 3,061.2 s (this run stores the wall time in the record and the README quotes it from there). Its claims are not quoted anywhere.

### Exploratory: earlier N=3 per row (not a rate)

These rows are small-N with one fixed task text, and they come from the earlier design in which the model passed `scenario` itself and the blocking variant used `slow_api`, `failing_api` and `unresponsive_api`. Do not quote them as rates; the evaluation above supersedes them, and its `wait_seconds=0` finding differs from the `hang` row below.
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
