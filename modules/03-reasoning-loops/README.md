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
| Evaluation: 5 variants x 10 seeds x 3 reps, about 450,000 tokens, about 25 min | `python eval_reasoning_loops.py --seeds 101-110 --reps 3 --workers 4` (the notebook only loads the saved record) | Yes |

## Files

| File | Purpose |
|------|---------|
| `tools.py` | Ambiguous tools (cause retries), booking tools with `SUCCESS`/`FAILED`, and `search_flights_clear`/`check_hotel_price_clear` (same prices, clear final state). Prices are seeded: call `tools.seed(n)` before a run |
| `hooks.py` | `DebounceHook(window_size, max_repeats)`; `LimitToolCounts` with `get_stats()` (attempted, executed, blocked) |
| `loop_scripted_model.py` | Scripted fake model for Part A (adapted from `tests/scripted_model.py`) |
| `eval_reasoning_loops.py` | Evaluation runner (seeds x reps, worker processes), grading, `stats` summary and paired comparisons, `--summarize`, `--regrade` |
| `test_reasoning_loops.py` | Live scenarios, `run_once(key, seed)`, `--runs N --save` |
| `../../src/token_lab/m03_helpers.py` | Executed vs blocked from message history, deterministic grader against ground truth (`grade_budget_answer`), loop definition, older completeness heuristics |

## What the measurements show

Record: `docs/validation-results/module03_reasoning-loops_gpt-4o-mini_eval_20261214T003630Z.json`. Model `gpt-4o-mini` (OpenAI), temperature 0, strands-agents 1.69.0, 2026-12-14. Design under [docs/evaluation-standard.md](../../docs/evaluation-standard.md): price seeds 101 to 110 x 3 repetitions = **30 trials per variant**, all five variants on the identical (seed, rep) trials, tokens MEASURED from provider usage. The prompt is the owner's source prompt ("persistent travel agent ... search again"), the query is "cheapest flight NYC to Paris under $400 and a hotel under $200/night".

- **Loop** = more than 4 executed tool calls (the task needs 2). Executed and blocked calls come from the message history and agree with the hook counters.
- **Correct** is graded by code (`token_lab.m03_helpers.grade_budget_answer`) against the prices the executed tools returned in the same run: the answer must state the cheapest flight and the cheapest hotel price seen (or say that none is within budget, without calling an over-budget price "within budget"). **Valid** is the lenient grade: any in-budget price the tools returned is accepted. **Faithful** = every dollar figure in the answer came from a tool result or is one of the two budgets.
- Variants: ambiguous tools (baseline); `DebounceHook(window_size=3)`; `DebounceHook(window_size=6)`; `LimitToolCounts(2 per tool)` on the same task; the same tools and the same prices with a clear `SUCCESS: ... prices are final` message (`clear_search`).
- The grader and the windows were developed on seeds 1 to 3 (the earlier N=3 record); the evaluation seeds were not used while developing them.

| Variant | Correct (cheapest) k/n (95% Wilson) | Valid (any in-budget price) k/n | Loop k/n, completed trials (95% Wilson) | Executed median (IQR) | Blocked median (calls blocked in k trials) | Tokens median (IQR) [min-max] | Faithful k/n | Errors |
|---|---|---|---|---|---|---|---|---|
| ambiguous tools, no hook (baseline) | 9/30 (0.17-0.48) | 24/30 (0.63-0.90) | 30/30 (0.89-1.00) | 8 (8-10) | 0 (0) | 2,864 (2,848-3,917) [1,962-6,476] | 30/30 | 0 |
| DebounceHook(window_size=3) | 8/30 (0.14-0.44) | 23/30 (0.59-0.88) | 30/30 (0.89-1.00) | 8 (8-10) | 0 (0) | 2,866 (2,846-3,905) [1,971-6,485] | 26/30 | 0 |
| DebounceHook(window_size=6) | 15/30 (0.33-0.67) | 19/30 (0.46-0.78) | 22/27 (0.63-0.92) | 5 (5-6) | 3 (25) | 3,418 (2,660-5,342) [1,912-8,403] | 29/30 | 3 |
| LimitToolCounts(2 per tool) | 16/30 (0.36-0.70) | 22/30 (0.56-0.86) | 0/30 (0.00-0.11) | 4 (4-4) | 2 (30) | 1,931 (1,924-2,570) [1,594-3,761] | 29/30 | 0 |
| clear SUCCESS state in the tool result | 8/30 (0.14-0.44) | 26/30 (0.70-0.95) | 29/30 (0.83-0.99) | 6.5 (6-8) | 0 (0) | 2,850 (2,116-3,063) [1,728-4,248] | 28/30 | 0 |

| Comparison (baseline -> variant) | Pairs | Correct: both / only base / only variant / neither | Correct diff (95% CI) | Valid diff (95% CI) | Loop-free diff (95% CI) | Token ratio median (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|
| ambiguous->debounce | 30 | 6 / 3 / 2 / 19 | -0.03 (-0.17, +0.10) | -0.03 (-0.23, +0.17) [no detectable change in correctness] | +0.00 (+0.00, +0.00) [no detectable change in loops] | 1.00 (1.00, 1.00) | correctness: no detectable change in correctness; no detectable change in tokens |
| ambiguous->debounce_w6 | 30 | 6 / 3 / 9 / 12 | +0.20 (+0.00, +0.40) | -0.17 (-0.43, +0.10) [no detectable change in correctness] | +0.19 (+0.04, +0.33) [fewer loops (interval above 0)] | 1.17 (1.02, 1.40) | correctness: no detectable change in correctness; more tokens |
| ambiguous->limit_budget | 30 | 5 / 4 / 11 / 10 | +0.23 (-0.03, +0.47) | -0.07 (-0.30, +0.17) [no detectable change in correctness] | +1.00 (+1.00, +1.00) [fewer loops (interval above 0)] | 0.67 (0.49, 0.91) | correctness: no detectable change in correctness; fewer tokens |
| ambiguous->clear_search | 30 | 4 / 5 / 4 / 17 | -0.03 (-0.23, +0.17) | +0.07 (-0.13, +0.27) [no detectable change in correctness] | +0.03 (+0.00, +0.10) [no detectable change in loops] | 0.78 (0.72, 1.05) | correctness: no detectable change in correctness; no detectable change in tokens |

How to read it (every statement follows the verdicts above):

- **The loop reproduced in every baseline trial** (30/30, Wilson 0.89 to 1.00): median 8 executed calls where 2 are needed.
- **`DebounceHook(window_size=3)` changed nothing**: it blocked 0 calls in all 30 trials, so its trials equal the baseline (token ratio 1.00, interval 1.00 to 1.00). The loop alternates flight and hotel, so no call repeats inside a 3-call window.
- **`DebounceHook(window_size=6)` reduced loops** (loop-free difference +0.19, interval +0.04 to +0.33, over the 27 trials that finished) **and used more tokens** (median ratio 1.17, interval 1.02 to 1.40). It blocked calls in 25 of the 27 completed trials, but 22 of those still ended with more than 4 executed calls. In 3 trials (seed 107, all three repetitions) the model kept re-asking for the blocked calls until Strands raised `EventLoopException: maximum recursion depth exceeded`; those count as errors and incorrect, and their call counts are not used because the message history is trimmed.
- **`LimitToolCounts(2 per tool)` removed loops by construction** (0/30; it cannot execute more than 4 calls) and used **fewer tokens** (median ratio 0.67, interval 0.49 to 0.91). Correctness: no detectable change (strict +0.23, interval -0.03 to +0.47; lenient -0.07, interval -0.30 to +0.17).
- **Clear tool states did not stop the loop here**: 29/30 trials still had more than 4 executed calls (executed median 6.5 vs 8). Tokens: no detectable change (ratio 0.78, interval 0.72 to 1.05). Correctness: no detectable change. This is a different result from the earlier N=3 booking scenario, which was a different two-call task (see below).
- **No variant was detectably more correct** by the standard's rule. The strict grade favors any variant that executes fewer calls, because fewer searches leave fewer cheaper prices that the answer could miss; read the strict difference for `window_size=6` (+0.20, interval +0.00 to +0.40) and for the limit with that in mind. The lenient grade shows no detectable change in any comparison.
- **Baseline answers are mostly valid but rarely the cheapest seen**: 24/30 valid, 9/30 strict. The model usually reports the first in-budget price and ignores a cheaper one from a later search.
- The 30 trials per variant are 10 independent price sets, each run 3 times; repetitions at temperature 0 differ only by model nondeterminism (the three repetitions of a seed had identical call counts and tokens in 1 of 50 (variant, seed) groups). The intervals treat the 30 trials as independent, so they are somewhat narrow.
- Not tested: the three-city `hard_limits` query as a paired evaluation (only the N=3 exploratory run below), other models, other prompts, the window size that exactly matches the alternation (4, exercise 1).

**Budget:** the evaluation used 453,270 MEASURED total tokens (150 trials, about 3,000 per trial) and about 25 minutes with 4 worker processes. Cost at the time of writing is about the price of 0.45 M tokens of gpt-4o-mini; check current pricing.

Regrade or reprint without calling the model: `python eval_reasoning_loops.py --summarize ../../docs/validation-results/module03_reasoning-loops_gpt-4o-mini_eval_20261214T003630Z.json` (or `--regrade`). Run it again: `python eval_reasoning_loops.py --seeds 101-110 --reps 3 --workers 4`.

### Exploratory: earlier N=3 per scenario (not a rate)

These rows are small-N and use an older text heuristic for "complete". They are kept for the two scenarios the evaluation does not cover (the three-city `LimitToolCounts` query and the booking tools). Do not quote them as rates.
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
