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

In `lean` and `cheapest`, which offer is the cheapest is decided by code, so the model cannot mis-read it. The token saving comes with that. Whether the answers are also more repeatable is measured, not assumed (section "Determinism" below). If the question changes (see the exercise), the code has already thrown away what the model needs.

## Run it

```bash
cd modules/05-observability-and-cost
python run_eval.py --seeds 12 --save ../../docs/validation-results   # the evaluation behind the claims
python run_cost_report.py                                    # one run per variant (exploratory)
python run_cost_report.py --runs 3 --save ../../docs/validation-results
python run_cost_report.py --runs 5 --temperature 0.7         # sampling on, so runs differ (exploratory)
LLM_TEMPERATURE=0.7 python run_determinism.py                # 12 seeds x 5 repetitions, near-tie query (the determinism record)
python ../../scripts/restat.py <record.json>                 # recompute the paired stats (stats_v2) of an existing record
```

Open `05_cost_report.ipynb` for the same flow cell by cell (executed against `gpt-4o-mini`, outputs kept).

## Tools used

| Tool | What it does | Key behavior |
|------|--------------|--------------|
| `search_flights_naive(origin, destination, date)` | Returns all 12 generated offers as indented JSON | Large result re-sent as input on every later cycle; the model picks the minimum |
| `search_flights_lean(origin, destination, date)` | Python returns the 3 cheapest offers, 6 fields each | Same data source, far fewer tokens, the choice is made by code |
| `search_flights_cheapest(origin, destination, date)` | Python returns only the single cheapest offer, 6 fields | Smallest result, the choice is made by code, cannot answer other questions |

Data is generated from a fixed seed in `local_tools.py`: no API key for the tools, no network.

## The check

`check_answer` (in `local_tools.py`) requires the cheapest `offer_id` AND the cheapest price, to the cent, in the answer. The earlier version checked only the id, so an answer with the right id and a wrong price counted as correct. `tests/test_m05_cost.py` covers right id with wrong price and the reverse.

## What the measurements show

Record: [`docs/validation-results/module05_cost-report_gpt-4o-mini_eval_20261214T003809Z.json`](../../docs/validation-results/module05_cost-report_gpt-4o-mini_eval_20261214T003809Z.json). `gpt-4o-mini` via openai, temperature 0.0, strands-agents 1.69.0, 2026-12-14T00:38:09Z. **12 seeds** x 3 queries = **36 trials per variant, the same 36 for every variant** (`run_eval.py`). Each trial is a freshly generated offer set of 6 to 24 offers. Query 1 is a standard set, query 2 a near-tie (the two cheapest differ by 1 to 50 cents), query 3 alternates between an exact tie (either tied id is correct) and a currency trap (the naive output carries a distractor `price_eur` field whose order differs from the USD order). The grader (`grade_cheapest`, unit-tested with real answers) requires an acceptable offer id, no other offer id of the trial, and the USD price to the cent, all computed in Python from the seed. No trial ended in an error. Tokens are provider-reported (MEASURED).

The paired numbers are `stats_v2` in the record, written by `scripts/restat.py` from the raw rows under the current evaluation standard: the unit is the seed (the 3 queries of a seed form one cluster in the bootstrap), correctness needs the interval AND the exact McNemar p below 0.05, and the token metric is the ratio of summed tokens. The older `stats` block in the file (median ratio, no McNemar) is superseded by `stats_v2`.

| Variant | Correct (k/n, 95% Wilson) | Tokens median (IQR) | min-max | errors |
|---|---|---|---|---|
| naive | 28/36 (62% to 88%) | 4,862 (3,300 to 5,765) | 2,178 to 7,964 | 0 |
| lean | 36/36 (90% to 100%) | 583 (581 to 586) | 576 to 594 | 0 |
| cheapest | 36/36 (90% to 100%) | 462 (461 to 466) | 456 to 473 | 0 |

| Comparison (a -> b) | Paired table | Mean diff in success (cluster 95% CI) | McNemar exact p | Sum token ratio b/a (cluster 95% CI) | Verdict |
|---|---|---|---|---|---|
| naive -> lean | both=28 / only naive=0 / only lean=8 / neither=0 | +0.222 (+0.111 to +0.333) | 0.008 | 0.123 (0.113 to 0.135) | more correct; fewer tokens |
| naive -> cheapest | both=28 / only naive=0 / only cheapest=8 / neither=0 | +0.222 (+0.111 to +0.333) | 0.008 | 0.097 (0.089 to 0.107) | more correct; fewer tokens |
| lean -> cheapest | both=36 / only lean=0 / only cheapest=0 / neither=0 | +0.000 (+0.000 to +0.000) | 1.000 | 0.793 (0.792 to 0.794) | no detectable change in correctness; fewer tokens |

Seed-level sign test (rule 8 of the standard, `python scripts/seed_sign_test.py`): per seed, the net number of right trials (lean or cheapest minus naive). The harness is better on 7 seeds, worse on 0 and tied on 5 (p = 0.016). Naive was right in 2 of 3 trials on several seeds where the harness was right in 3 of 3, which a majority-per-seed count hides (it would read 1 / 0 / 11, p = 1.00). The trial-level McNemar (p = 0.008) and the seed-level test both pass, so the main README reports these two rows as more correct.

Correct by kind (naive / lean / cheapest): near-tie 7/12, 12/12, 12/12; standard 10/12, 12/12, 12/12; exact tie 6/6, 6/6, 6/6; currency trap 5/6, 6/6, 6/6.

Reading it:

- **Fewer tokens, with a stated range.** Summed over the 36 shared trials, lean used 0.123 of the naive tokens (0.113 to 0.135) and cheapest 0.097 (0.089 to 0.107). Naive grows with the number of offers (2,178 to 7,964 tokens); lean and cheapest barely move (576 to 594 and 456 to 473). Cheapest is 0.793 of lean (0.792 to 0.794).
- **More correct on this task.** Naive got 28/36. All 8 misses are in trials where lean and cheapest were right, and in all 8 misses the model named the second-cheapest offer (five near-tie trials, two standard, one currency trap; checked against the seeded offers). In lean and cheapest, Python picks the minimum and the model only copies one value: 36/36 for both. The paired difference is +0.222 (+0.111 to +0.333) with exact McNemar p = 0.008 (8 discordant trials, all in favour of lean or cheapest), so both conditions of rule 8 hold.
- **Lean against cheapest: no detectable change in correctness** (36/36 both). Cheapest is smaller, and it cannot answer a different question (see the exercise).
- Exact ties were all handled (6/6 in every variant); the tied ids are both accepted.
- Sampling and a second model: see [module 06](../06-open-model-lab/). With sampling on, the naive miss rate was the same on this set (28/36), and `gpt-4o` missed 1 of 36.

### Determinism: are the answers more repeatable?

Record: [`docs/validation-results/module05_determinism_gpt-4o-mini_20261214T022222Z.json`](../../docs/validation-results/module05_determinism_gpt-4o-mini_20261214T022222Z.json) (complete, 180 rows, answers included). `gpt-4o-mini`, **temperature 0.7**, the near-tie query kind (the hard one: the two cheapest offers differ by 1 to 50 cents), **12 seeds x 5 repetitions per seed**, the same trials for all three variants (`run_determinism.py`, `token_lab.consistency`, standard rule 9). The seed is the unit.

| Variant | Seeds | Same graded outcome in all 5 reps (k/n, Wilson) | Right in all 5 reps (k/n, Wilson) | Wrong in all 5 reps | Pooled right (descriptive) | Mean distinct offer ids per seed | Seeds naming one id (k/n, Wilson) |
|---|--:|---|---|--:|--:|--:|---|
| naive | 12 | 9/12 (47% to 91%) | 6/12 (25% to 75%) | 3 | 38/60 | 1.25 | 9/12 (47% to 91%) |
| lean | 12 | 12/12 (76% to 100%) | 12/12 (76% to 100%) | 0 | 60/60 | 1.00 | 12/12 (76% to 100%) |
| cheapest | 12 | 12/12 (76% to 100%) | 12/12 (76% to 100%) | 0 | 60/60 | 1.00 | 12/12 (76% to 100%) |

Seed-level exact McNemar: "right in all 5 reps", naive against lean and naive against cheapest, 0 against 6 seeds, p = 0.031. "Same graded outcome in all 5 reps" and "names one id", naive against lean or cheapest, 0 against 3 seeds, p = 0.25: **no detectable difference in outcome consistency or in the number of ids named**.

- **Supported:** with lean or cheapest the model was right in all 5 repetitions on all 12 seeds (60/60 runs). Naive was right in all 5 repetitions on 6 of 12 seeds; 3 seeds were wrong in all 5, and 3 flipped between right and wrong (for example seed 10: right in 3 of 5, naming two different offers).
- **Not supported:** that naive is less *consistent*. Its graded outcome was identical in all repetitions on 9 of 12 seeds, because on 3 of those it was reliably wrong (seeds 1, 4 and 7 always named the second-cheapest offer; all 22 wrong naive runs in this record named the second-cheapest offer). The difference 9/12 against 12/12 has p = 0.25. The gain is correctness in every repetition, not a detectable change in how often the outcome repeats.
- Scope: one model, one query kind, 12 seeds (intervals 76% to 100% at 12/12), tool outputs that are themselves deterministic. The result does not say anything about open-ended questions.

Superseded / exploratory (not quoted): the single-run cells in `05_cost_report.ipynb`, and the earlier record `module05_cost-report_gpt-4o-mini_20261213T223654Z.json` (one route, N=3 at temperature 0, which repeated the same trial). Earlier local runs on `qwen2.5:3b` and `7b` (id-only check) are in `docs/validation-results/`.

## Rerun the evaluation

```bash
python run_eval.py --seeds 12 --save ../../docs/validation-results
```

Token budget: about 210,000 provider-reported tokens for the 108 runs of the evaluation (naive about 4,800 per trial, lean about 580, cheapest about 460), and 346,898 (MEASURED: naive 284,148; lean 34,985; cheapest 27,765) for the 180 runs of the determinism record (`LLM_TEMPERATURE=0.7 python run_determinism.py`).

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

[Module 06](../06-open-model-lab/) runs this same comparison on a second model and with sampling on.
