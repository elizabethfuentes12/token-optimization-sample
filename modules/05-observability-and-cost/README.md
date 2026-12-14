# Module 05: See the cost, then cut it (capstone)

**Time: 20 minutes** (10 min guided run, 7 min exercise, 3 min wrap-up)

## Prerequisites (audience: some experience)

All previous modules, or at least their offline parts.

## What you will do

1. Read what the Strands SDK already measures for you: `result.metrics.get_summary()` returns token usage, reasoning cycles and per-tool timings with no extra setup.
2. Run one task with three tool outputs, changing only what the tool returns.
3. Compare MEASURED tokens, and check the answer for the offer id AND the price.

## The deterministic part

The model's job is the same in all three variants. What differs is where the work is done:

- `naive`: the tool returns 12 verbose offers and the model has to find the minimum itself.
- `lean`: the tool sorts the offers **in Python** (`sorted(...)[:3]` in `local_tools.py`) and returns the 3 cheapest.
- `cheapest`: the tool picks the single cheapest offer **in Python** (`min(...)`) and returns only that.

In `lean` and `cheapest`, which offer is the cheapest is decided by code, so it is the same on every run and cannot be mis-read by the model. The token saving comes with that. If the question changes (see the exercise), the code has already thrown away what the model needs.

## Run it

```bash
cd modules/05-observability-and-cost
python run_eval.py --seeds 12 --save ../../docs/validation-results   # the evaluation behind the claims
python run_cost_report.py                                    # one run per variant (exploratory)
python run_cost_report.py --runs 3 --save ../../docs/validation-results
python run_cost_report.py --runs 5 --temperature 0.7         # sampling on, so runs differ
```

Open `05_cost_report.ipynb` for the same flow cell by cell (executed against `gpt-4o-mini`, outputs kept).

## Tools used

| Tool | What it does | Key behavior |
|------|--------------|--------------|
| `search_flights_naive(origin, destination, date)` | Returns all 12 generated offers as indented JSON | Large result re-sent as input on every later cycle; the model picks the minimum |
| `search_flights_lean(origin, destination, date)` | Python returns the 3 cheapest offers, 6 fields each | Same data source, far fewer tokens, deterministic choice |
| `search_flights_cheapest(origin, destination, date)` | Python returns only the single cheapest offer, 6 fields | Smallest result, deterministic choice, cannot answer other questions |

Data is generated from a fixed seed in `local_tools.py`: no API key for the tools, no network.

## The check

`check_answer` (in `local_tools.py`) requires the cheapest `offer_id` AND the cheapest price, to the cent, in the answer. The earlier version checked only the id, so an answer with the right id and a wrong price counted as correct. `tests/test_m05_cost.py` covers right id with wrong price and the reverse.

## What the measurements show

Record: [`docs/validation-results/module05_cost-report_gpt-4o-mini_eval_20261214T003809Z.json`](../../docs/validation-results/module05_cost-report_gpt-4o-mini_eval_20261214T003809Z.json). `gpt-4o-mini` via openai, temperature 0.0, strands-agents 1.69.0, 2026-12-14T00:38:09Z. 12 seeds x 3 queries = **36 trials per variant, the same 36 for every variant** (`run_eval.py`). Each trial is a freshly generated offer set of 6 to 24 offers. Query 1 is a standard set, query 2 a near-tie (the two cheapest differ by 1 to 50 cents), query 3 alternates between an exact tie (either tied id is correct) and a currency trap (the naive output carries a distractor `price_eur` field whose order differs from the USD order). The grader (`grade_cheapest`, unit-tested with real answers) requires an acceptable offer id, no other offer id of the trial, and the USD price to the cent, all computed in Python from the seed. No trial ended in an error. Tokens are provider-reported (MEASURED).

| Variant | Correct (k/n, 95% Wilson) | Tokens median (IQR) | min-max | errors |
|---|---|---|---|---|
| naive | 28/36 (62% to 88%) | 4,862 (3,300 to 5,765) | 2,178 to 7,964 | 0 |
| lean | 36/36 (90% to 100%) | 583 (581 to 586) | 576 to 594 | 0 |
| cheapest | 36/36 (90% to 100%) | 462 (461 to 466) | 456 to 473 | 0 |

| Comparison (a -> b) | Paired table | Mean diff in success (95% CI) | Median token ratio b/a (95% CI) | Verdict |
|---|---|---|---|---|
| naive->lean | both=28 / only_naive=0 / only_lean=8 / neither=0 | +0.222 (+0.111 to +0.361) | 0.120 (0.107 to 0.147) | more correct (interval above 0); fewer tokens |
| naive->cheapest | both=28 / only_naive=0 / only_cheapest=8 / neither=0 | +0.222 (+0.111 to +0.361) | 0.095 (0.085 to 0.117) | more correct (interval above 0); fewer tokens |
| lean->cheapest | both=36 / only_lean=0 / only_cheapest=0 / neither=0 | +0.000 (+0.000 to +0.000) | 0.793 (0.792 to 0.794) | no detectable change in correctness; fewer tokens |

Correct by kind (naive / lean / cheapest): near-tie 7/12, 12/12, 12/12; standard 10/12, 12/12, 12/12; exact tie 6/6, 6/6, 6/6; currency trap 5/6, 6/6, 6/6.

Reading it:

- **Fewer tokens, with a stated range.** The paired median ratio is 0.120 for lean against naive (interval 0.107 to 0.147) and 0.095 for cheapest against naive (0.085 to 0.117). Naive grows with the number of offers (2,178 to 7,964 tokens); lean and cheapest barely move (576 to 594 and 456 to 473). Cheapest is 0.793 of lean (0.792 to 0.794).
- **More correct on this task, and the reason is the harness.** Naive got 28/36. All 8 misses are in trials where lean and cheapest were right, and in all 8 misses the model named the second-cheapest offer (five near-tie trials, two standard, one currency trap; checked against the seeded offers). In lean and cheapest, Python picks the minimum and the model only copies one value, so the miss disappears: 36/36 for both. The paired difference is +0.222 (interval +0.111 to +0.361) for both comparisons, so the interval is above 0.
- **Lean against cheapest: no detectable change in correctness** (36/36 both). Cheapest is smaller, and it cannot answer a different question (see the exercise).
- Exact ties were all handled (6/6 in every variant); the tied ids are both accepted.
- Sampling on or off does not change this picture: see [module 06](../06-open-model-lab/), which reruns the same 36 trials at temperature 0.7 and on `gpt-4o`.

Exploratory (not quoted): the single-run cells in `05_cost_report.ipynb` and the earlier record `module05_cost-report_gpt-4o-mini_20261213T223654Z.json` (one route, N=3 at temperature 0, which repeated the same trial). Earlier local runs on `qwen2.5:3b` and `7b` (id-only check) are in `docs/validation-results/`.

## Rerun the evaluation

```bash
python run_eval.py --seeds 12 --save ../../docs/validation-results
```

Token budget: about 210,000 provider-reported tokens for the 108 runs (naive about 4,800 per trial, lean about 580, cheapest about 460).

## Exercise

`cheapest` is smaller than `lean`. Predict where trimming hurts, then check: ask "of the three cheapest offers, which has the fewest stops". Break-even is the question the trimmed result can no longer answer. Solution: [`solutions/05_break_even.py`](../../solutions/05_break_even.py) checks it offline from the tool output (6 of the 15 seeded routes it tries are ones where `lean` can answer and `cheapest` cannot). Whether the live model then answers wrongly or calls the tool again is not measured here.

## Turn tokens into money (optional)

Set `PRICE_IN_PER_MTOK` and `PRICE_OUT_PER_MTOK` (USD per million tokens, from your provider's pricing page) and `run_cost_report.py` prints the cost of the measured tokens. To convert a saved record instead: `python scripts/tokens_to_cost.py <record.json> --price-in X --price-out Y`. The repository hard-codes no prices, so this is an estimate of cost, not a quote.

## Run the live part on the smallest model

The tutorial is about the harness, not the model. To run on a local open model (with [Ollama](https://ollama.com)):

```bash
ollama pull qwen2.5:3b        # 1.9 GB download
printf 'LLM_PROVIDER=ollama\nLLM_MODEL=qwen2.5:3b\n' > .env
python scripts/check_setup.py --live
```

Details and memory sizes: [docs/open-models.md](../../docs/open-models.md#smallest-model-download-and-context-size).

## Sources

Adapted from [observability-for-agents-sample-for-aws](https://github.com/elizabethfuentes12/observability-for-agents-sample-for-aws) (01-agent-metrics) and the measurement approach in [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws). Strands metrics docs: [strandsagents.com metrics guide](https://strandsagents.com/docs/user-guide/observability-evaluation/metrics/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).

## Next

[Module 06](../06-open-model-lab/) runs this same comparison on a second model and with sampling on, to measure spread.
