# Module 03: Stop reasoning loops that burn tokens

**Time: 25 minutes** (5 min idea, 5 min Part A scripted model, 10 min Part B live, 5 min exercise)

## Prerequisites (audience: some experience)

Agent loops and hook APIs. You should know how a tool result feeds the next model call. Part A and the offline demo need no key. Part B needs `pip install -r requirements.txt` and `OPENAI_API_KEY`. Open models: see [docs/open-models.md](../../docs/open-models.md).

## The problem

When a tool never says "done", some agents call it again and again ("More results may be available"). Each retry re-sends the whole conversation.

## The fix, and what it can and cannot do

1. Give tools clear terminal states (`SUCCESS`, `FAILED`).
2. Add a hook that cancels calls before they run: `DebounceHook(window_size, max_repeats)` blocks a repeated `(tool, input)`, `LimitToolCounts` caps calls per tool (both use `BeforeToolCallEvent.cancel_tool`).

The claim this module supports: **the hook's decision is deterministic.** Given the calls the model asks for, the same calls run and the same are blocked, every time (Part A, no network). What the model asks for is not deterministic, and a block does not always save tokens (Part B).

## Run it

| Step | Command | Needs a model? |
|------|---------|----------------|
| Replay a synthetic trace through `DebounceGuard` | `python offline_demo.py` | No |
| Part A: scripted model repeating one call, hooks vs no hook, identical in 3 runs | `test_reasoning_loops.ipynb` (first half) | No (needs strands) |
| Part B: gpt-4o-mini, 5 scenarios, N=3, writes a JSON record | `test_reasoning_loops.ipynb` (second half) or `python test_reasoning_loops.py --runs 3 --save` | Yes |

## Files

| File | Purpose |
|------|---------|
| `tools.py` | Ambiguous tools (cause retries) and clear-state tools. Prices are seeded: call `tools.seed(n)` before a run |
| `hooks.py` | `DebounceHook(window_size, max_repeats)`; `LimitToolCounts` with `get_stats()` (attempted, executed, blocked) |
| `loop_scripted_model.py` | Scripted fake model for Part A (adapted from `tests/scripted_model.py`) |
| `test_reasoning_loops.py` | Live scenarios, `run_once(key, seed)`, `--runs N --save` |
| `../../src/token_lab/m03_helpers.py` | Executed vs blocked from message history, answer completeness heuristics |

## Measured: gpt-4o-mini, temperature 0, N=3 per scenario

Record: `docs/validation-results/module03_reasoning-loops_gpt-4o-mini_20261213T223953Z.json` (MEASURED tool calls from the message history and provider-reported tokens; seeds 1 to 3 for tool prices). The prompt is the owner's source prompt ("persistent travel agent ... search again"); the earlier tutorial prompt did not loop.

| Scenario | Executed calls (mean, min to max) | Blocked (mean) | Total tokens (mean, min to max) | Answer complete |
|---|---|---|---|---|
| ambiguous, no hook | 6.7 (4 to 8) | 0 | 2,343 (1,267 to 2,887) | 3/3 |
| `DebounceHook(window_size=3)` | 6.7 (4 to 8) | 0 | 2,359 (1,267 to 2,917) | 3/3 |
| `DebounceHook(window_size=6)` | 5 (5 to 5) | 1.3 (0 to 2) | 2,380 (1,849 to 2,681) | 3/3 |
| clear SUCCESS/FAILED states | 2 | 0 | 502 (481 to 528) | 3/3 |
| `LimitToolCounts(2 per tool)`, three-city query | 4 | 2 | 1,033 (1,005 to 1,053) | 1/3 |

What this shows, and what it does not:

- **The loop reproduced** with the source prompt: in 2 of 3 runs the agent asked for 8 calls of the same two tools. With clear states the same model used 2 calls and about a fifth of the tokens, with no hook. Fixing the tool beat guarding it.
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

`python -m pytest -q tests/test_m03_helpers.py tests/test_m03_hooks.py tests/test_hooks_mechanism.py` (the hook tests use a scripted model: a mechanism test, not model behavior).

## Deep dive and original results

[DEEP_DIVE.md](DEEP_DIVE.md), copied from [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws). Its numbers (14, 12, 2 and 6 calls) are the author's earlier run, not reproduced here.
