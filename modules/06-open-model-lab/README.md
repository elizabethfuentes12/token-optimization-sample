# Module 06: Second model and spread

**Time: 20 minutes** (3 min setup check, 12 min runs, 5 min reading the spread)

## Prerequisites (audience: some experience)

Module 05. For an open model, a local OpenAI-compatible server with a tool-capable model (Ollama, vLLM or llama.cpp; see [docs/open-models.md](../../docs/open-models.md)). A second OpenAI model id works too. No AWS account is needed.

## What you will do

Module 05 gave one number per variant. This module adds no new scenario. It reruns the module 05 comparison (same tools, same prompt, same id-and-price check, via `run_comparison`) with ONE thing changed, and asks whether the saving survives:

1. **A second model:** `LLM_MODEL=gpt-4o`, or an open model through Ollama.
2. **Spread:** `--temperature 0.7` turns sampling on, so runs differ. At temperature 0 the spread in module 05 was zero.

A claim like "lean is cheaper" counts only when the paired token-ratio interval is below 1 (`token_lab.stats`), not when two single runs differ.

## Run it

```bash
cd modules/06-open-model-lab
python ../05-observability-and-cost/run_eval.py --scenario module06_second-model --temperature 0.7   # spread, 36 paired trials
python benchmark.py --runs 5 --temperature 0.7 --variants naive,lean,cheapest   # one route, exploratory
LLM_MODEL=gpt-4o python ../05-observability-and-cost/run_eval.py --scenario module06_second-model   # second model, 36 paired trials
LLM_MODEL=gpt-4o python benchmark.py --runs 3 --variants naive,lean,cheapest    # one route, exploratory
# open model:  LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:3b python benchmark.py --runs 5
```

`benchmark.py` writes `results/<scenario>_<model>_<timestamp>.json` (git-ignored; add `--out ../../docs/validation-results` to keep it) after EVERY run, `"complete": false` until the end, and prints a markdown table. Failed runs are recorded with their error, never dropped. Default variants are `naive,lean`.

## What the measurements show

Same 36 paired trials as [module 05](../05-observability-and-cost/) (12 seeds x 3 queries: standard, near-tie, exact tie or currency trap; same grader, id and USD price), run twice more with `run_eval.py --scenario module06_second-model`. All tokens are provider-reported (MEASURED); no trial ended in an error.

**Second model: `gpt-4o`, temperature 0.0.** Record: [`docs/validation-results/module06_second-model_gpt-4o_eval_20261214T004212Z.json`](../../docs/validation-results/module06_second-model_gpt-4o_eval_20261214T004212Z.json) (2026-12-14T00:42:12Z).

| Variant | Correct (k/n, 95% Wilson) | Tokens median (IQR) | min-max | errors |
|---|---|---|---|---|
| naive | 35/36 (86% to 100%) | 4,859 (3,298 to 5,766) | 2,177 to 7,963 | 0 |
| lean | 36/36 (90% to 100%) | 585 (580 to 586) | 575 to 592 | 0 |
| cheapest | 36/36 (90% to 100%) | 464 (463 to 468) | 458 to 469 | 0 |

| Comparison (a -> b) | Paired table | Mean diff in success (95% CI) | Median token ratio b/a (95% CI) | Verdict |
|---|---|---|---|---|
| naive->lean | both=35 / only_naive=0 / only_lean=1 / neither=0 | +0.028 (+0.000 to +0.083) | 0.121 (0.107 to 0.147) | no detectable change in correctness; fewer tokens |
| naive->cheapest | both=35 / only_naive=0 / only_cheapest=1 / neither=0 | +0.028 (+0.000 to +0.083) | 0.096 (0.086 to 0.117) | no detectable change in correctness; fewer tokens |
| lean->cheapest | both=36 / only_lean=0 / only_cheapest=0 / neither=0 | +0.000 (+0.000 to +0.000) | 0.796 (0.795 to 0.798) | no detectable change in correctness; fewer tokens |

**Spread: `gpt-4o-mini`, temperature 0.7 (sampling on).** Record: [`docs/validation-results/module06_second-model_gpt-4o-mini_eval_20261214T004453Z.json`](../../docs/validation-results/module06_second-model_gpt-4o-mini_eval_20261214T004453Z.json) (2026-12-14T00:44:53Z).

| Variant | Correct (k/n, 95% Wilson) | Tokens median (IQR) | min-max | errors |
|---|---|---|---|---|
| naive | 28/36 (62% to 88%) | 4,861 (3,301 to 5,766) | 2,178 to 7,966 | 0 |
| lean | 36/36 (90% to 100%) | 584 (581 to 587) | 577 to 594 | 0 |
| cheapest | 36/36 (90% to 100%) | 463 (461 to 466) | 456 to 471 | 0 |

| Comparison (a -> b) | Paired table | Mean diff in success (95% CI) | Median token ratio b/a (95% CI) | Verdict |
|---|---|---|---|---|
| naive->lean | both=28 / only_naive=0 / only_lean=8 / neither=0 | +0.222 (+0.111 to +0.361) | 0.120 (0.107 to 0.147) | more correct (interval above 0); fewer tokens |
| naive->cheapest | both=28 / only_naive=0 / only_cheapest=8 / neither=0 | +0.222 (+0.111 to +0.361) | 0.096 (0.085 to 0.117) | more correct (interval above 0); fewer tokens |
| lean->cheapest | both=36 / only_lean=0 / only_cheapest=0 / neither=0 | +0.000 (+0.000 to +0.000) | 0.794 (0.793 to 0.794) | no detectable change in correctness; fewer tokens |

Reading it:

- **Tokens: the saving holds on both.** The paired median ratio for lean against naive is 0.121 on `gpt-4o` (0.107 to 0.147) and 0.120 at temperature 0.7 (0.107 to 0.147). Cheapest against naive is 0.096 on both. These match module 05 within the interval, so the saving does not depend on this model or on the sampling.
- **Correctness: `gpt-4o` is better at the naive task, and the lean advantage shrinks to nothing detectable.** `gpt-4o` got 35/36 on naive; the one miss is a currency-trap trial. The paired difference naive to lean is +0.028 (interval +0.000 to +0.083), which the stats read as "no detectable change in correctness". `gpt-4o-mini` at temperature 0.7 got 28/36 on naive, the same as at temperature 0 in module 05, and the same paired difference (+0.222, interval +0.111 to +0.361: more correct with lean). With sampling on, nothing changed in the success table on this set.
- **Spread is small compared with the saving.** Interquartile ranges of lean at temperature 0.7 are 581 to 587 tokens, naive 3,301 to 5,766; the naive range is driven by the number of offers, not by sampling. A token column is not a spread measurement here, because the 36 trials differ in size.
- Lean and cheapest were 36/36 on every model and temperature. Correctness for them is at ceiling, so those rows only support a token claim, not a correctness claim, against each other.
- `gpt-4o` and `gpt-4o-mini` are two sizes of one vendor. Do not read this as "model size does not matter", or as a statement about open models: the earlier `qwen2.5` records (id-only check, N=5) are in `docs/validation-results/`.

Exploratory (not quoted): the earlier records `module06_second-model-spread_*` (one route, N=3 or 5).

Token budget: about 210,000 tokens per model for the 108 runs, so about 420,000 for the two records above.

## Questions to answer from your own table

1. Does your server report usage? If "Usage reported" says NO, the token columns are zeros and the run proves nothing about cost.
2. Is the paired token-ratio interval below 1 (`token_lab.stats.paired`)? If it includes 1, you have not shown a saving.
3. Did `correct` stay at N/N for every variant? A cheaper wrong answer is not a win.

## Exercise

Run the protocol on a second model or with `--temperature` above 0, then run `python ../../solutions/06_spread_report.py <your record.json>`. It prints mean, standard deviation and range per variant and says which variants are cheaper in every run. Compare the naive-to-lean ratio, not absolute tokens across models.

## Stretch exercise

Add a variant to `local_tools.VARIANTS` (for example a tool with a `max_price` argument) and see whether it keeps its ranking.

## Sources

Protocol design follows the variance guidance in [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws). The scenario comes from [module 05](../05-observability-and-cost/).
