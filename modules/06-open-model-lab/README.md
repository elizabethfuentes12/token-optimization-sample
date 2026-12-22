# Module 06: Second model and run-to-run variation

> Note: OpenAI retires `gpt-4o` and `gpt-4.1` on 2027-01-14. The commands below use the replacements (`gpt-6-luna`, `gpt-6.2-sol`); the records and tables below were measured on `gpt-4o-mini` / `gpt-4o` and are kept as history.

**Time: 20 minutes** (3 min setup check, 12 min runs, 5 min reading the tables)

## Prerequisites (audience: some experience)

Module 05. For an open model, a local OpenAI-compatible server with a tool-capable model (Ollama, vLLM or llama.cpp; see [docs/open-models.md](../../docs/open-models.md)). A second OpenAI model id works too. No AWS account is needed.

## What you will do

Module 05 gave one number per variant. This module adds no new scenario. It reruns the module 05 comparison (same tools, same prompt, same id-and-price check, via `run_comparison`) with ONE thing changed, and asks whether the saving survives:

1. **A second model:** `LLM_MODEL=gpt-6.2-sol`, or an open model through Ollama.
2. **Sampling on:** `--temperature 0.7` turns sampling on. This gives one run per trial, so it shows whether the module 05 result survives sampling. It does **not** measure how much answers vary from run to run: that needs repetitions of the same input, which is the determinism record of [module 05](../05-observability-and-cost/#determinism-are-the-answers-more-repeatable) (12 seeds x 5 repetitions).

A claim like "lean is cheaper" counts only when the interval of the summed-token ratio is below 1, and "more correct" only when the success-difference interval is above 0 and the exact McNemar p is below 0.05 (`token_lab.stats`, `scripts/restat.py`).

## What changes in the flow?

```mermaid
flowchart LR
    R05["Module 05 trials: 12 seeds x 3 queries"] --> A["gpt-4o-mini, temperature 0 (module 05 record)"]
    R05 --> B["gpt-6.2-sol, LLM_MODEL=gpt-6.2-sol"]
    R05 --> C["gpt-4o-mini, --temperature 0.7"]
    A --> CMP["Same paired verdicts?"]
    B --> CMP
    C --> CMP
    CMP --> OWN["Your agent: one technique, same protocol"]
```

## Run it

```bash
cd modules/06-open-model-lab
python ../05-observability-and-cost/run_eval.py --scenario module06_second-model --temperature 0.7   # sampling on, 36 paired trials (1 run each)
python benchmark.py --runs 5 --temperature 0.7 --variants naive,lean,cheapest   # one route, exploratory
LLM_MODEL=gpt-6.2-sol python ../05-observability-and-cost/run_eval.py --scenario module06_second-model   # second model, 36 paired trials
LLM_MODEL=gpt-6.2-sol python benchmark.py --runs 3 --variants naive,lean,cheapest    # one route, exploratory
# open model:  LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:3b python benchmark.py --runs 5
```

`benchmark.py` writes `results/<scenario>_<model>_<timestamp>.json` (git-ignored; add `--out ../../docs/validation-results` to keep it) after EVERY run, `"complete": false` until the end, and prints a markdown table. Failed runs are recorded with their error, never dropped. Default variants are `naive,lean`.

## What the measurements show

Same 36 paired trials as [module 05](../05-observability-and-cost/) (**12 seeds** x 3 queries: standard, near-tie, exact tie or currency trap; same grader, id and USD price), run twice more with `run_eval.py --scenario module06_second-model`. All tokens are provider-reported (MEASURED); no trial ended in an error. The paired numbers are the `stats_v2` blocks written by `scripts/restat.py` (unit = seed, exact McNemar, sum token ratio).

**Second model: `gpt-4o`, temperature 0.0.** Record: [`docs/validation-results/module06_second-model_gpt-4o_eval_20261214T004212Z.json`](../../docs/validation-results/module06_second-model_gpt-4o_eval_20261214T004212Z.json) (2026-12-14T00:42:12Z).

| Variant | Correct (k/n, 95% Wilson) | Tokens median (IQR) | min-max | errors |
|---|---|---|---|---|
| naive | 35/36 (86% to 100%) | 4,859 (3,298 to 5,766) | 2,177 to 7,963 | 0 |
| lean | 36/36 (90% to 100%) | 585 (580 to 586) | 575 to 592 | 0 |
| cheapest | 36/36 (90% to 100%) | 464 (463 to 468) | 458 to 469 | 0 |

| Comparison (a -> b) | Paired table | Mean diff in success (cluster 95% CI) | McNemar exact p | Sum token ratio b/a (cluster 95% CI) | Verdict |
|---|---|---|---|---|---|
| naive -> lean | both=35 / only naive=0 / only lean=1 / neither=0 | +0.028 (+0.000 to +0.083) | 1.000 | 0.123 (0.113 to 0.136) | no detectable change in correctness; fewer tokens |
| naive -> cheapest | both=35 / only naive=0 / only cheapest=1 / neither=0 | +0.028 (+0.000 to +0.083) | 1.000 | 0.098 (0.090 to 0.108) | no detectable change in correctness; fewer tokens |
| lean -> cheapest | both=36 / only lean=0 / only cheapest=0 / neither=0 | +0.000 (+0.000 to +0.000) | 1.000 | 0.796 (0.795 to 0.797) | no detectable change in correctness; fewer tokens |

**Sampling on: `gpt-4o-mini`, temperature 0.7, one run per trial.** Record: [`docs/validation-results/module06_second-model_gpt-4o-mini_eval_20261214T004453Z.json`](../../docs/validation-results/module06_second-model_gpt-4o-mini_eval_20261214T004453Z.json) (2026-12-14T00:44:53Z).

| Variant | Correct (k/n, 95% Wilson) | Tokens median (IQR) | min-max | errors |
|---|---|---|---|---|
| naive | 28/36 (62% to 88%) | 4,861 (3,301 to 5,766) | 2,178 to 7,966 | 0 |
| lean | 36/36 (90% to 100%) | 584 (581 to 587) | 577 to 594 | 0 |
| cheapest | 36/36 (90% to 100%) | 463 (461 to 466) | 456 to 471 | 0 |

| Comparison (a -> b) | Paired table | Mean diff in success (cluster 95% CI) | McNemar exact p | Sum token ratio b/a (cluster 95% CI) | Verdict |
|---|---|---|---|---|---|
| naive -> lean | both=28 / only naive=0 / only lean=8 / neither=0 | +0.222 (+0.111 to +0.333) | 0.008 | 0.123 (0.113 to 0.136) | more correct; fewer tokens |
| naive -> cheapest | both=28 / only naive=0 / only cheapest=8 / neither=0 | +0.222 (+0.111 to +0.333) | 0.008 | 0.097 (0.090 to 0.108) | more correct; fewer tokens |
| lean -> cheapest | both=36 / only lean=0 / only cheapest=0 / neither=0 | +0.000 (+0.000 to +0.000) | 1.000 | 0.793 (0.792 to 0.794) | no detectable change in correctness; fewer tokens |

Seed-level sign test for these `gpt-4o-mini` at 0.7 rows (rule 8 of the standard, `python scripts/seed_sign_test.py`): net right trials per seed, the harness is better on 7 seeds, worse on 0, tied on 5 (p = 0.016). The trial-level McNemar gives p = 0.008, so both tests pass and the main README reports these rows as more correct. On `gpt-4o` the seed-level result is 1 / 0 / 11 (p = 1.00), no detectable change.

Reading it:

- **Tokens: the saving holds on both.** Summed over the 36 shared trials, lean used 0.123 of the naive tokens on `gpt-4o` (0.113 to 0.136) and on `gpt-4o-mini` at temperature 0.7 (0.113 to 0.136). Cheapest used 0.098 (0.090 to 0.108) and 0.097 (0.090 to 0.108). These match module 05 (0.123 and 0.097), so the saving does not depend on this model or on sampling being on.
- **Correctness on `gpt-4o`: no detectable change.** `gpt-4o` got 35/36 on naive; the one miss is a currency-trap trial. The paired difference naive to lean is +0.028 (interval +0.000 to +0.083, McNemar p = 1.0), which is no detectable change. The module 05 correctness result (more correct with lean) was measured on `gpt-4o-mini` only and does not transfer to `gpt-4o` on this set.
- **Correctness with sampling on: same result as temperature 0.** `gpt-4o-mini` at temperature 0.7 got 28/36 on naive, the same count as at temperature 0 in module 05, and the same paired result (+0.222, interval +0.111 to +0.333, McNemar p = 0.008). With one run per trial this says the result survived sampling on this set. It does not say how stable each answer is.
- **How much do answers vary between runs?** Not measured by these two records. The variation measurement is the module 05 determinism record (12 seeds x 5 repetitions at temperature 0.7, `gpt-4o-mini`): lean and cheapest were right in all 5 repetitions on 12 of 12 seeds (76% to 100%), naive on 6 of 12 (25% to 75%), exact McNemar p = 0.031. The share of seeds with the same graded outcome in every repetition was not detectably different between naive (9/12) and lean or cheapest (12/12, p = 0.25). Nothing was repeated at 5 repetitions on `gpt-4o`, so there is no variation measurement for it. The token columns above are not a variation measure either: the 36 trials differ in size (6 to 24 offers).
- Lean and cheapest were 36/36 on every model and temperature. Correctness for them is at ceiling, so those rows only support a token claim against each other.
- `gpt-4o` and `gpt-4o-mini` are two sizes of one vendor. Do not read this as "model size does not matter", or as a statement about open models.


Token budget: about 210,000 tokens per model for the 108 runs, so about 420,000 for the two records above; the module 05 determinism record adds 346,898.

## Questions to answer from your own table

1. Does your server report usage? If "Usage reported" says NO, the token columns are zeros and the run proves nothing about cost.
2. Is the paired token-ratio interval below 1 (`token_lab.stats.paired`)? If it includes 1, you have not shown a saving.
3. Did `correct` stay at N/N for every variant? A cheaper wrong answer is not a win.

## Exercise

Run the protocol on a second model or with `--temperature` above 0, then run `python ../../solutions/06_spread_report.py <your record.json>`. For a `module0*_determinism_*` record it prints, per variant, the seeds right in every repetition and the seeds with the same graded outcome in every repetition (with Wilson intervals). For an ordinary eval record it prints the sum token ratio and the range per variant. Compare ratios, not absolute tokens across models.

## Stretch exercise

Add a variant to `local_tools.VARIANTS` (for example a tool with a `max_price` argument) and see whether it keeps its ranking.

## Sources

Protocol design follows the variance guidance in [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws). The scenario comes from [module 05](../05-observability-and-cost/).
