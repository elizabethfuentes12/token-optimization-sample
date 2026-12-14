# Module 03: Stop reasoning loops that burn tokens

**Time: 25 minutes** (5 min idea, 5 min Part A scripted model, 10 min Part B live, 5 min exercise)

## Prerequisites (audience: some experience)

Agent loops and hook APIs. You should know how a tool result feeds the next model call. Part A and the offline demo need no key. Part B needs `pip install -r requirements.txt` and `OPENAI_API_KEY`. Open models: see [docs/open-models.md](../../docs/open-models.md).

## The problem

When a tool never says "done", some agents call it again and again ("More results may be available"). Each retry re-sends the whole conversation.

## The fix, and what it can and cannot do

1. Give tools clear terminal states (`SUCCESS`, `FAILED`). Worth doing, but in the evaluation below a `SUCCESS ... prices are final` message did not stop this loop.
2. Add a hook that cancels calls before they run: `DebounceHook(window_size, max_repeats)` blocks a repeated `(tool, input)`, `LimitToolCounts` caps calls per tool (both use `BeforeToolCallEvent.cancel_tool`).

The claim this module supports: **the hook's decision is deterministic.** Given the calls the model asks for, the same calls run and the same are blocked, every time (Part A, no network). What the model asks for is not deterministic, and a block does not always save tokens (Part B).

## Run it

| Step | Command | Needs a model? |
|------|---------|----------------|
| Replay a synthetic trace through `DebounceGuard` | `python offline_demo.py` | No |
| Part A: scripted model repeating one call, hooks vs no hook, identical in 3 runs | `test_reasoning_loops.ipynb` (first half) | No (needs strands) |
| Part B (exploratory): gpt-4o-mini, 5 scenarios, N=3, writes a JSON record | `test_reasoning_loops.ipynb` (second half) or `python test_reasoning_loops.py --runs 3 --save` | Yes |
| Evaluation: 5 variants x 30 seeds x 1 rep, about 500,000 tokens, about 15 min (plus any trial that hits the recursion limit) | `python eval_reasoning_loops.py --seeds 201-230 --reps 1 --workers 4` (the notebook only loads the saved record) | Yes |

## Files

| File | Purpose |
|------|---------|
| `tools.py` | Ambiguous tools (cause retries), booking tools with `SUCCESS`/`FAILED`, and `search_flights_clear`/`check_hotel_price_clear` (same prices, clear final state). Search prices are a fixed catalog per seed (`token_lab.m03_helpers.seed_catalog`: three fares and one hotel price, the same on every call); call `tools.seed(n)` before a run |
| `hooks.py` | `DebounceHook(window_size, max_repeats)`; `LimitToolCounts` with `get_stats()` (attempted, executed, blocked) |
| `loop_scripted_model.py` | Scripted fake model for Part A (adapted from `tests/scripted_model.py`) |
| `eval_reasoning_loops.py` | Evaluation runner (seeds x reps, worker processes), grading, `stats` summary and paired comparisons, `--summarize`, `--regrade` |
| `test_reasoning_loops.py` | Live scenarios, `run_once(key, seed)`, `--runs N --save` |
| `../../src/token_lab/m03_helpers.py` | Executed vs blocked from message history, seed-derived ground truth (`seed_catalog`, `seed_truth`) and the negation-aware grader (`grade_seed_answer`, `grade_with_truth`; `grade_budget_answer` is the secondary "what the run saw" grade), loop definition, older completeness heuristics |

## What the measurements show

Record: `docs/validation-results/module03_reasoning-loops_gpt-4o-mini_eval_20261214T022451Z.json` (supersedes `..._eval_20261214T003630Z.json`, see "Why the first evaluation was replaced"). Model `gpt-4o-mini` (OpenAI), temperature 0, strands-agents 1.69.0, 2026-12-14. Design under [docs/evaluation-standard.md](../../docs/evaluation-standard.md): **30 seeds** (price catalogs 201 to 230, not used while developing the grader) x 1 repetition x 5 variants = 30 trials per variant, all five variants on the identical seeds. **The unit of independence is the seed**: intervals resample whole seeds (cluster bootstrap) and "Seeds" below is n_independent. Tokens are MEASURED from provider usage. The prompt is the owner's source prompt ("persistent travel agent ... search again"); the query is "cheapest flight NYC to Paris under $400 and a hotel under $200/night".

- **Ground truth comes from the seed** (`token_lab.m03_helpers.seed_truth`): each seed fixes three airline fares (200 to 800 USD) and one nightly hotel price (150 to 450 USD) that the tools return on every call, so a retry never changes a price and the correct answer does not depend on how many calls a run made. "Under $400" is strictly below 400. In 18 of the 30 seeds the flight is in budget and the hotel is not, in 9 neither is, in 2 both are and in 1 only the hotel is. A hotel in budget is therefore rare here (3 seeds).
- **Correct** = both parts right by `grade_with_truth`: the cheapest in-budget price is stated and nothing contradicts it (a clause that calls it "over", "above" or "exceeding" the budget, or says no option is under it), or, when nothing is in budget, the answer says so (or gives the cheapest price) and calls no price within budget. Sentences about other options ("AirLine B $656 is over budget") and about other thresholds ("no flights under $350") do not count as contradictions. Real answers that the first grader accepted and that call a correct price "over budget" are unit tests (`tests/test_m03_eval.py`). The wording check is still a heuristic; every answer is in the record. A second grade, **correct vs what the run saw** (the answer against the executed tool results), is in the record; with fixed prices it equals the primary grade in every comparison below.
- **Loop** = more than 4 executed tool calls (the task needs 2). Executed and blocked calls come from the message history and agree with the hook counters.
- Variants: ambiguous tools (baseline); `DebounceHook(window_size=3)`; `DebounceHook(window_size=6)`; `LimitToolCounts(2 per tool)`; the same tools and prices with a clear `SUCCESS: ... prices are final` message (`clear_search`).

| Variant | Seeds | Correct vs seed truth k/n (95% Wilson) | Loop k/n, completed trials (95% Wilson) | Executed calls median (IQR) | Trials with blocked calls | Tokens median (IQR) [min-max] | Errors |
|---|---|---|---|---|---|---|---|
| ambiguous tools, no hook (baseline) | 30 | 26/30 (0.70-0.95) | 28/30 (0.79-0.98) | 10 (8-10) | 0/30 | 3,896 (2,848-3,927) [654-7,464] | 0 |
| `DebounceHook(window_size=3)` (teaching point) | 30 | 28/30 (0.79-0.98) | 28/30 (0.79-0.98) | 8.5 (8-10) | 0/30 | 3,388 (2,844-3,934) [652-12,673] | 0 |
| `DebounceHook(window_size=6)` | 30 | 27/30 (0.74-0.97) | 26/29 (0.74-0.96) | 6 (6-7) | 27/29 | 3,561 (2,671-5,298) [654-8,882] | 1 |
| `LimitToolCounts(2 per tool)` | 30 | 27/30 (0.74-0.97) | 0/30 (0.00-0.11) | 4 (4-4) | 28/30 | 2,789 (2,489-3,455) [654-5,376] | 0 |
| clear `SUCCESS ... prices are final` in the tool result | 30 | 26/30 (0.70-0.95) | 24/30 (0.63-0.90) | 6 (6-8) | 0/30 | 2,092 (2,064-3,099) [694-3,800] | 0 |

| Comparison (baseline -> variant) | Seeds | Correct: both / only base / only variant / neither | McNemar exact p | Correct diff (cluster 95% CI) | Token ratio, sum (cluster 95% CI) | Verdict |
|---|---|---|---|---|---|---|
| ambiguous->debounce | 30 | 26 / 0 / 2 / 2 | 0.5000 | +0.07 (+0.00, +0.17) | 1.03 (0.90, 1.17) | no detectable change in correctness; no detectable change in tokens |
| ambiguous->debounce_w6 | 30 | 23 / 3 / 4 / 0 | 1.0000 | +0.03 (-0.13, +0.20) | 1.12 (0.97, 1.31) | no detectable change in correctness; no detectable change in tokens |
| ambiguous->limit_budget | 30 | 24 / 2 / 3 / 1 | 1.0000 | +0.03 (-0.10, +0.20) | 0.82 (0.72, 0.94) | no detectable change in correctness; fewer tokens |
| ambiguous->clear_search | 30 | 25 / 1 / 1 / 3 | 1.0000 | +0.00 (-0.10, +0.10) | 0.66 (0.58, 0.75) | no detectable change in correctness; fewer tokens |

Secondary outcome, loop-free (completed trials only):

| Comparison | Loop-free diff (cluster 95% CI) | McNemar exact p | Reading |
|---|---|---|---|
| ambiguous->debounce | +0.00 (+0.00, +0.00) | 1.0000 | no detectable change in loops |
| ambiguous->debounce_w6 | +0.03 (+0.00, +0.10) | 1.0000 | no detectable change in loops |
| ambiguous->limit_budget | +0.93 (+0.83, +1.00) | <0.0001 | fewer loops (interval above 0) |
| ambiguous->clear_search | +0.13 (+0.03, +0.27) | 0.1250 | no detectable change in loops |

How to read it (every statement follows the verdicts above; a claim needs an interval and the exact McNemar p below 0.05):

- **The loop reproduced** in the baseline: 28/30 completed trials (Wilson 0.79 to 0.98) with a median of 10 executed calls where 2 are needed.
- **No variant changed correctness detectably.** All four McNemar p-values are 0.50 or above and every interval includes 0. Correctness was 26/30 for the baseline and 26/30 to 28/30 for the others. With 30 seeds only large differences are visible; the discordant pairs are 2 to 7 per comparison.
- **`DebounceHook(window_size=3)` is a no-op on this loop, which is a teaching point, not a variant result.** It blocked 0 calls in all 30 trials: the loop alternates flight and hotel, so no call repeats inside a 3-call window. The window has to match the loop's period (smallest working window here is 4, exercise 1 and `solutions/03_alternating_loop.py`). The row still differs from the baseline (executed calls differ in 15 of 30 seeds and tokens in 26 of 30, sum ratio 1.03, interval 0.90 to 1.17) with no hook action at all, so **that is the noise of the design at temperature 0**: a token difference smaller than about 15% cannot be told from it.
- **`DebounceHook(window_size=6)`: inconclusive.** Correctness: no detectable change (p = 1.00). Tokens: sum ratio 1.12, interval 0.97 to 1.31, so neither fewer nor more tokens is supported. Loops: it blocked calls in 27 of 29 completed trials, yet 26 of the 29 still ended with more than 4 executed calls (loop-free difference +0.03, p = 1.00). In seed 219 the model kept re-asking for blocked calls until Strands raised `EventLoopException: maximum recursion depth exceeded`; that trial counts as an error and incorrect, has no measured tokens and no usable call counts, and ran for more than 15 minutes. The earlier claim that this window used more tokens did not replicate.
- **`LimitToolCounts(2 per tool)` used fewer tokens and removed loops by construction**: sum ratio 0.82 (interval 0.72 to 0.94), 28/30 -> 0/30 loops by construction (the cap makes more than 4 calls impossible; loop-free difference +0.93, p < 0.0001). Correctness: no detectable change (+0.03, interval -0.10 to +0.20, p = 1.00).
- **Clear tool states used fewer tokens and did not stop the loop**: sum ratio 0.66 (interval 0.58 to 0.75; executed median 6 against 10), but 24/30 trials still had more than 4 executed calls (loop-free difference +0.13, interval +0.03 to +0.27, p = 0.125, which does not meet the McNemar rule). Correctness: no detectable change. This differs from the superseded record (no token saving); the cause was not isolated. The tool results now carry the same prices on every call, which may change how the model reads a repeated result.
- **Where the baseline is wrong**: 4 of 30 baseline answers were incorrect (seeds 210, 217, 220, 227), all four for the same reason: an in-budget flight ($273, $217, $312, $306) was reported as above the $400 budget. Read the answers in the record.
- Caveats: one model, one prompt, one query; prices are fixed per seed, so this tests "retry with no new information"; the hotel is almost never in budget (3 of 30 seeds), so the hotel half of the grade mostly tests "says none"; the grader is a clause-level heuristic. Not tested: the three-city `hard_limits` query as a paired evaluation, other models, other prompts, a spread analysis with repetitions above temperature 0 (rule 9 of the standard: no determinism claim is made).

**Budget:** the evaluation used 495,645 MEASURED total tokens (150 trials, about 3,300 per trial) with 4 worker processes; 149 trials took about 15 minutes; the one recursion-limit trial (seed 219) ran for more than 15 minutes on its own. Cost at the time of writing is about the price of 0.5 M tokens of gpt-4o-mini; check current pricing.

Reprint without calling the model: `python eval_reasoning_loops.py --summarize ../../docs/validation-results/module03_reasoning-loops_gpt-4o-mini_eval_20261214T022451Z.json` (or `--regrade` to apply the current grader to the stored answers). Run it again: `python eval_reasoning_loops.py --seeds 201-230 --reps 1 --workers 4`.

### Why the first evaluation was replaced

`module03_reasoning-loops_gpt-4o-mini_eval_20261214T003630Z.json` is marked `superseded_by` in the JSON. An audit found: (1) ground truth was the cheapest price among the calls the run executed, which favours variants that make fewer calls; (2) the grader accepted answers that state the correct price but call it over budget (6 of its 150 rows: `limit_budget` 101/1 and 101/3, `clear_search` 105/1, `debounce` 109/2, `debounce_w6` 109/3, `ambiguous` 109/1); (3) three repetitions of a seed at temperature 0 were counted as independent trials. Its claims (window 6 "more correct", "loop-free", token ratios) are not quoted anywhere.

### Exploratory: earlier N=3 per scenario (not a rate)

These rows are small-N, use an older text heuristic for "complete" and were taken when the search tools returned a new random price on every call (they predate the fixed per-seed catalog). They are kept for the two scenarios the evaluation does not cover (the three-city `LimitToolCounts` query and the booking tools). Do not quote them as rates.
Record: `docs/validation-results/module03_reasoning-loops_gpt-4o-mini_20261213T223953Z.json` (MEASURED tool calls from the message history and provider-reported tokens; seeds 1 to 3 for tool prices). The prompt is the owner's source prompt ("persistent travel agent ... search again"); the earlier tutorial prompt did not loop.

| Scenario | Executed calls (mean, min to max) | Blocked (mean) | Total tokens (mean, min to max) | Answer complete |
|---|---|---|---|---|
| ambiguous, no hook | 6.7 (4 to 8) | 0 | 2,343 (1,267 to 2,887) | 3/3 |
| `DebounceHook(window_size=3)` | 6.7 (4 to 8) | 0 | 2,359 (1,267 to 2,917) | 3/3 |
| `DebounceHook(window_size=6)` | 5 (5 to 5) | 1.3 (0 to 2) | 2,380 (1,849 to 2,681) | 3/3 |
| clear SUCCESS/FAILED states | 2 | 0 | 502 (481 to 528) | 3/3 |
| `LimitToolCounts(2 per tool)`, three-city query | 4 | 2 | 1,033 (1,005 to 1,053) | 1/3 |

What this shows, and what it does not:

- **The loop reproduced** with the source prompt: in 2 of 3 runs the agent asked for 8 calls of the same two tools. The clear-state row is a different, two-call booking task, not the same query with a clearer tool, so it does not show that clear states fix the loop. The controlled comparison (same task, same prices) is in the evaluation above, where clear states did not stop the loop.
- **`DebounceHook(window_size=3)` blocked 0 calls.** The loop alternates flight, hotel, flight, hotel, so no call repeats inside a 3-call window (see the offline trace and exercise 1).
- **Window 6 blocked calls but did not save tokens on average** (2,343 vs 2,380; one run went from 4 calls to 5 with 0 blocked, 1,267 to 1,849 tokens). After a block the model keeps calling other tools. No saving is claimed.
- **The hard limit stopped the agent before it finished.** With 2 calls per tool and three cities, 2 of 3 final answers did not give a price for all three cities (one said it could not search Tokyo because of the limit). It also capped cost: 4 executed calls in every run. Cost ceiling and task completeness trade against each other; set the limit from the task.
- The old display summed attempts (`tool_counts`) and called them calls. Executed and blocked are now separate.
- Run-to-run spread is large at temperature 0 (4 vs 8 calls with the same prompt, different seeded prices). N=3 shows the shape, not a rate.
- Completeness is a heuristic on the answer text. For the three-city check it requires a dollar figure that appears in an executed tool result near the city name; it does not verify the figure belongs to that city. Read the saved answers in the JSON.

## Exercises

1. Find the smallest `DebounceGuard` window that blocks the alternating trace. Solution: `solutions/03_alternating_loop.py`.
2. Make `DebounceGuard` also stop endless calls with different arguments. Solution: `solutions/03_total_call_budget.py`.
3. Stretch: raise `LIMITS` to 3 per tool, rerun `hard_limits`, and compare completeness and tokens. Then replace the duplicate-call guard with one that compares normalized arguments, and write three retry patterns that defeat the naive guard.

## Tests

`python -m pytest -q tests/test_m03_helpers.py tests/test_m03_eval.py tests/test_m03_hooks.py tests/test_hooks_mechanism.py` (the hook tests use a scripted model: a mechanism test, not model behavior).

## Deep dive and original results

[DEEP_DIVE.md](DEEP_DIVE.md), copied from [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws). Its numbers (14, 12, 2 and 6 calls) are the author's earlier run, not reproduced here.
