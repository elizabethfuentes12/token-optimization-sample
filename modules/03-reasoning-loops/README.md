# Module 03: Stop reasoning loops that burn tokens

**Time: 25 minutes** (5 min idea, 5 min offline replay, 10 min live comparison, 5 min exercise)

## Prerequisites (advanced audience)

Agent loops and hook APIs. You should know how a tool result feeds the next model call.

## The problem

When a tool never says "done", agents call it again and again ("More results may be available"). Each retry re-sends the whole conversation.

## The fix

1. Give tools clear terminal states (`SUCCESS`, `FAILED`).
2. Add a guard that cancels duplicate calls before they run (`DebounceHook` using `BeforeToolCallEvent.cancel_tool`) and caps calls per tool (`LimitToolCounts`).

## Run it

| Step | Command | Needs a model? |
|------|---------|----------------|
| A. Replay a synthetic looping trace through a guard | `python offline_demo.py` | No |
| B. Measured comparison: ambiguous tools, hook, clear states | `test_reasoning_loops.ipynb` | Yes |

The offline trace is a simulation. Only the notebook measures a real model.

## Tools used

| Tool | What it does | Key behavior |
|------|--------------|--------------|
| `search_flights` | Searches flights | Ambiguous: always ends with "More results may be available", which invites retries |
| `check_hotel_price` | Checks a hotel price | Ambiguous: "prices fluctuate" |
| `book_flight`, `book_hotel` | Book an option | Clear: return `SUCCESS` or `FAILED`, so the agent can stop |

## Run the live part on the smallest model

The tutorial is about the harness, not the model, so the live parts are written for the smallest model that did the job in our runs. Download it once (with [Ollama](https://ollama.com)):

```bash
ollama pull qwen2.5:3b        # 1.9 GB download
printf 'LLM_PROVIDER=ollama\nLLM_MODEL=qwen2.5:3b\n' > .env
python scripts/check_setup.py --live
```

Memory measured on our CPU sandbox: the model runner used about 2.3 GB resident at Ollama's default 4096-token context and about 3.3 GB at 32768. Optional second model to compare sizes: `ollama pull qwen2.5:7b` (4.7 GB). Details: [docs/open-models.md](../../docs/open-models.md#smallest-model-download-and-context-size).

## Measured so far: PARTIAL, the loop did not reproduce

On `qwen2.5:3b` (N=1 per variant) the model called the ambiguous tool twice and stopped, with and without the persistent prompt. `DebounceHook` blocked 0 calls and cost slightly more tokens (974 vs 922), so **no saving is claimed**. The hooks were not shown cancelling a call on a live model. To test them anyway, `tests/test_hooks_mechanism.py` drives the real hooks with a scripted fake model that repeats the same tool call. That is a mechanism test, not model behavior: it proves the hooks cancel calls as designed, not how often real models loop. To see a real loop you need a model or prompt that retries; that is open work.

## Exercise

Make `DebounceGuard` also stop endless calls with different arguments. Try before reading `solutions/03_total_call_budget.py`.

## Deep dive and original results

[DEEP_DIVE.md](DEEP_DIVE.md), copied from [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws).

## Stretch exercise (for fast finishers)

Replace the duplicate-call guard with one that compares normalized arguments, not raw strings. Write three adversarial retry patterns that defeat the naive guard and show yours catches them.
