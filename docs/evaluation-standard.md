# Evaluation standard

Every number in this tutorial's READMEs, notebooks and slides follows this standard. A result that
does not meet it is labelled **exploratory** and never used as a claim.

## Why

Three runs at temperature 0 on one dataset mostly repeat the same trial. A tutorial that teaches
measurement has to measure well: independent inputs, enough trials, intervals, and comparisons on the
same inputs.

## Rules

1. **Independent inputs.** Each module defines a family of inputs generated from a seed (datasets,
   prices, jobs, requests). A claim uses at least **10 seeds**. Where size matters (context overflow),
   use at least **3 sizes**.
2. **Trials.** At least **30 trials per variant** for a claim (for example 10 seeds x 3 sizes x 1
   repetition, or 10 seeds x 3 repetitions). Temperature 0 unless the module studies spread.
3. **Paired design.** Every variant runs on exactly the same (seed, size, repetition) trials, so
   differences come from the harness, not from the data.
4. **Ground truth in code.** The correct answer is computed in Python from the seeded input. Graders
   are deterministic functions with unit tests, including at least one known-correct and one
   known-wrong answer from a real run.
5. **Held-out data.** Anything tuned while writing the module (tool descriptions, rules, thresholds,
   labels) is also evaluated on a held-out set that was not used to tune it. The held-out result is the
   one quoted.
6. **Units of independence.** The independent unit is the **seed** (one generated input), not the
   repetition. Repetitions of a seed at temperature 0 are not independent, so intervals resample whole
   seeds (cluster bootstrap). Report the number of seeds next to n.
7. **What is reported.** For each variant: success k/n with a **95% Wilson interval**; MEASURED
   (server-reported) total tokens as median, interquartile range, min and max; errors (exceptions,
   max-token stops). For each comparison (`token_lab.stats.paired`): the paired success table, the
   exact McNemar p-value, the mean paired difference in success with a cluster-bootstrap 95% interval,
   and the **primary token metric: the ratio of summed tokens, sum(b) / sum(a), over the shared trials**,
   with a cluster-bootstrap 95% interval. The sum ratio is what a budget pays and does not hide a cost
   that lands on a subset of trials (retries, polling). The median per-trial ratio is secondary.
8. **When a claim is allowed.** "More correct" only if the success-difference interval is above 0
   AND the McNemar p-value is below 0.05. "Fewer tokens" only if the sum-ratio interval is below 1.
   Otherwise the README says "no detectable difference" in plain words. "More tokens" only if the
   sum-ratio interval is above 1. McNemar is computed on trial pairs. When a seed has several trials,
   also report a seed-level sign test on the net number of right trials per seed (for each seed, right
   trials of b minus right trials of a; b is better if above 0, a is better if below 0, a tie if 0; exact
   two-sided binomial on the non-ties; `scripts/seed_sign_test.py`), and a correctness claim needs both
   tests below 0.05. The net keeps within-seed differences; a majority outcome per seed is not used,
   because it discards them. A cost is stated as plainly as a saving. Claims are scoped to what was measured (for example "agreement with labels" when labels
   are not capability ground truth).
9. **Determinism.** A claim that the harness makes answers more deterministic needs a consistency
   measurement: at least 5 repetitions per seed at temperature above 0, reporting the share of seeds
   whose graded outcome is the same in every repetition, per variant.
10. **Records.** Every claim cites a JSON record in `docs/validation-results/` with the environment
   (model, provider, temperature, package versions, date, git SHA and whether the tree was dirty), the
   seeds and sizes, the raw per-trial rows
   (answers included) and the summary produced by `token_lab.stats`.
11. **Exploratory runs.** Single runs, small N, one seed, or mechanism demos (scripted models) are
   allowed in notebooks to teach, labelled **exploratory** or **mechanism**, and never quoted as rates.
12. **Budget.** Each module states its approximate token budget for the full evaluation, so an attendee
    knows what a rerun costs.

## Tools

- `token_lab.stats`: `wilson`, `describe_tokens`, `success_summary`, `mcnemar_exact`, `paired`
  (cluster bootstrap by seed, sum ratio), `verdict`, `summarize`.
- `token_lab.bench`: environment info and incremental JSON records.
- `scripts/seed_sign_test.py`: the seed-level sign test of rule 8 (net right trials per seed) for the README correctness rows, from saved records; the majority-per-seed version is printed only as an informational column.
