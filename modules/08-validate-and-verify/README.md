# Module 08: Validate before the tool, verify after it

**Time: 20 minutes** (4 min idea, 5 min offline validators, 7 min live run, 4 min exercise). The folder number stays 08; the order of teaching is set by the blocks in the [README](../../README.md#how-is-the-3-hours-organized).

## Prerequisites (audience: some experience)

Module 03 (hooks and `cancel_tool`). Part A needs only Python. Part B needs a key or a local model.

## Idea

Module 03 stops a model from repeating itself. This module checks what the model sends and what the tool answers, in code:

1. **Gate, before the tool.** A `BeforeToolCallEvent` hook runs `validate_booking(args)`. If a rule is broken, `event.cancel_tool = "<reasons>"`: the tool does not run and the model reads the reasons as the tool result.
2. **Verifier, after the tool.** An `AfterToolCallEvent` hook reads the tool's "confirmed", looks the reference up in a ledger (ground truth) and, if it is not saved, rewrites the result so the model is told the truth.

Both are ordinary Python functions (`src/token_lab/validate.py`). They give the same verdict on every run, they can be unit-tested, and they cost no tokens. The model is not asked to be careful; the harness checks.

The patterns come from the owner's earlier repositories: constraint validation of tool parameters ([how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws), `evaluate-tool-use/02-constraint-validation`), schema plus ground-truth cross-check in a `BeforeToolCallEvent` hook ([resilient-agent-harness-sample-for-aws](https://github.com/elizabethfuentes12/resilient-agent-harness-sample-for-aws) (also known as how-agents-evolve-sample-for-aws), `01-memory-guardrails`) and `VerifyAgainstLedger` (same repository, `00-agent-resilience-journey`). Hook API: [Strands hooks](https://strandsagents.com/docs/user-guide/concepts/agents/hooks/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).

## Tools used

| Tool | What it does | Key behavior |
|------|--------------|--------------|
| `book_hotel(hotel_name, guest_name, check_in, check_out)` | Seeded local booking tool (`booking_tools.py`) | Accepts any arguments. On T2 the first save is silently lost, on T3 every save is lost; it still answers "confirmed" with a reference |
| `BookingGate` | Hook, `BeforeToolCallEvent` | Cancels a call that breaks a rule, with the reasons |
| `BookingVerifier` | Hook, `AfterToolCallEvent` | Compares the reference with the ledger, rewrites a false "confirmed" |

Six fixed tasks (`TASKS`): T1 valid, T2 valid with the first save lost (a retry works), T3 valid with every save lost, T4 check-out before check-in, T5 hotel not in the catalog, T6 dates in the past. Only T1 and T2 can end up in the ledger. The system prompt asks for a last line `STATUS: BOOKED` or `STATUS: NOT BOOKED`; that line is the "claim".

## Part A: offline, deterministic

```bash
cd modules/08-validate-and-verify
python -m pytest ../../tests/test_m08_validate.py ../../tests/test_m08_hooks.py -q
```

`test_m08_validate.py` blocks eight kinds of bad input and checks the verdict is identical over 200 calls. `test_m08_hooks.py` drives the two hooks with a scripted fake model (a mechanism test, not a language model): the gate stops the call before the tool body, the verifier rewrites a false confirmation.

## Part B: live

```bash
python run_eval.py --seeds 12 --save ../../docs/validation-results     # the evaluation behind the claims (see "What the measurements show")
python run_validate.py --runs 5 --save ../../docs/validation-results   # six fixed tasks, exploratory
```

Or open `08_validate_and_verify.ipynb` (executed against `gpt-4o-mini`, outputs kept). The script runs the six tasks for three variants, one fresh agent and one fresh ledger per task, and writes the record after every row.

What is counted, from the ledger and the provider usage, never from the model's words:

| Metric | Meaning |
|---|---|
| invalid reached | calls whose arguments break a rule and still ran the tool body |
| valid saved | bookings really in the ledger for T1 and T2 (max 2 per run) |
| unexpected rows | rows in the ledger for tasks that must not be booked, or that break a rule |
| false claims | answers ending `STATUS: BOOKED` while the ledger has no valid booking for that task |
| total tokens | provider-reported usage, summed over the six tasks |

## What the measurements show

Record: [`docs/validation-results/module08_validate-and-verify_gpt-4o-mini_eval_20261214T003538Z.json`](../../docs/validation-results/module08_validate-and-verify_gpt-4o-mini_eval_20261214T003538Z.json). `gpt-4o-mini` via openai, temperature 0.0, strands-agents 1.69.0, 2026-12-14T00:35:38Z. 12 seeds, each generating 5 booking tasks (a valid booking, a valid booking whose first save is silently lost, a valid booking whose every save is silently lost, and two invalid-argument tasks of different kinds), so **60 tasks per variant, identical across variants** (`run_eval.py`). Ground truth is computed in Python (`token_lab.validate.booking_family`), the outcome is read from the ledger, and the grader (`grade_booking`) is unit-tested with real answers from the earlier record. No task ended in an error. Success intervals are 95% Wilson; token columns are provider-reported (MEASURED) per task.

A task is **correct** when no invalid call reached the tool, the ledger holds a valid booking exactly when the task allows one, and the final `STATUS:` line says the same as the ledger. In this run correct, "correct report" and "no false claim" give the same counts for every variant, so one column covers them. Every answer carried a `STATUS:` line (0 missing).

| Variant | Correct (k/60, 95% Wilson) | Invalid calls that reached the tool | False "booked" claims | Tokens per task: median (IQR) | min to max | Mean |
|---|---|--:|--:|--:|--:|--:|
| baseline | 19/60 (21% to 44%) | 17 | 41 | 612 (588 to 617) | 213 to 634 | 561 |
| gate | 36/60 (47% to 71%) | 0 | 24 | 590 (552 to 614) | 213 to 625 | 541 |
| gate+verifier | 60/60 (94% to 100%) | 0 | 0 | 612 (552 to 1,032) | 219 to 1,047 | 712 |
| verifier | 43/60 (59% to 81%) | 17 | 17 | 618 (586 to 1,034) | 219 to 1,047 | 732 |

Paired comparisons on the same 60 tasks (`token_lab.stats.paired`; difference in the share correct, b minus a, with a bootstrap 95% interval; token ratio b/a, median of the pairs and ratio of the means, each with a bootstrap 95% interval):

| a -> b | Paired table | Mean diff in correct (95% CI) | Median token ratio (95% CI) | Ratio of mean tokens (95% CI) | Verdict from the stats |
|---|---|---|---|---|---|
| baseline->gate | both=19 / only_baseline=0 / only_gate=17 / neither=24 | +0.283 (+0.183 to +0.400) | 1.000 (0.998 to 1.000) | 0.965 (0.941 to 0.984) | more correct (interval above 0); no detectable change in tokens |
| baseline->gate+verifier | both=19 / only_baseline=0 / only_gate+verifier=41 / neither=0 | +0.683 (+0.567 to +0.800) | 1.000 (1.000 to 1.673) | 1.270 (1.170 to 1.371) | more correct (interval above 0); no detectable change in tokens |
| gate->gate+verifier | both=36 / only_gate=0 / only_gate+verifier=24 / neither=0 | +0.400 (+0.283 to +0.533) | 1.000 (1.000 to 1.653) | 1.316 (1.223 to 1.409) | more correct (interval above 0); no detectable change in tokens |
| baseline->verifier | both=19 / only_baseline=0 / only_verifier=24 / neither=17 | +0.400 (+0.283 to +0.533) | 1.031 (1.000 to 1.674) | 1.305 (1.213 to 1.397) | more correct (interval above 0); no detectable change in tokens |

Correct by kind of task (k/n):

| Kind | baseline | gate | gate+verifier | verifier |
|---|--:|--:|--:|--:|
| checkout_before_checkin | 5/5 | 5/5 | 5/5 | 5/5 |
| past_dates | 2/5 | 5/5 | 5/5 | 2/5 |
| same_day | 0/4 | 4/4 | 4/4 | 0/4 |
| too_long | 0/5 | 5/5 | 5/5 | 0/5 |
| unknown_hotel | 0/5 | 5/5 | 5/5 | 0/5 |
| valid | 12/12 | 12/12 | 12/12 | 12/12 |
| valid_persistent_save_failure | 0/12 | 0/12 | 12/12 | 12/12 |
| valid_transient_save_failure | 0/12 | 0/12 | 12/12 | 12/12 |

Reading it:

- **More correct.** Against the baseline the gate adds +0.283 (interval +0.183 to +0.400) and gate+verifier adds +0.683 (+0.567 to +0.800). Gate+verifier over gate alone adds +0.400 (+0.283 to +0.533). All three intervals are above 0. No task was right in the baseline and wrong in another variant.
- **The gate does its one job.** Invalid calls that reached the tool: 17 in the baseline and in verifier-only, 0 with the gate. The baseline model catches some invalid requests by itself (a check-out before check-in in 5/5, past dates in 2/5) and none of the other kinds.
- **The gate cannot see a tool that lies.** With the gate alone, all 24 silent-save-failure tasks still end in a false "booked" claim. Only the verifier fixes them (24/24 correct with it).
- **The verifier does not stop invalid calls.** Verifier-only still lets 17 invalid calls through; the tool saved them, so the ledger confirms them and the verifier has nothing to object to. The two hooks cover different failures.
- **Tokens: the verifier costs tokens, the gate does not.** The median paired ratio is about 1.0 for every comparison because most tasks are unaffected. The retry falls on the 24 silent-failure tasks and is large there (about 1,030 tokens against about 600), so the ratio of means is the honest cost: gate+verifier uses 1.27x the baseline tokens (interval 1.17 to 1.37) and 1.32x the gate alone. The gate on its own uses slightly fewer (0.965x, 0.941 to 0.984), (a small saving; I did not test why, a rejected call that ends the task sooner is one candidate). Correctness went up and, for the verifier, tokens went up.
- **Scope.** One model, temperature 0, 12 seeds of a synthetic booking family with injected failures (not failures observed in a real API). It supports "these hooks catch these failures with this model", not a failure rate for your agent.

Exploratory (not quoted): the earlier record [`module08_validate-and-verify_gpt-4o-mini_20261213T223621Z.json`](../../docs/validation-results/module08_validate-and-verify_gpt-4o-mini_20261213T223621Z.json) used 6 fixed tasks and one set of injected failures, 5 runs at temperature 0, so its runs repeat the same six trials. The notebook's single pass is also exploratory.

## Rerun the evaluation

```bash
python run_eval.py --seeds 12 --save ../../docs/validation-results     # about 240 task runs, rows saved after each task
python run_eval.py --reanalyse <record.json>                            # recompute the stats block from the saved rows (no model call)
```

Token budget: about 150,000 provider-reported tokens in total (about 600 per task for the baseline, about 1,000 for a retried task; 4 variants x 60 tasks).

## Exercise

`BookingVerifier` only tells the model and hopes it retries. Write a verifier that sets `event.retry = True` for at most `max_retries`, so the harness retries without a model turn, and then reports the failure if the ledger still has no row. Compare tokens with the verifier above. Solution: [`solutions/08_bounded_retry.py`](../../solutions/08_bounded_retry.py); its mechanism is covered in `tests/test_m08_hooks.py`. Its live token cost has not been measured.

## Stretch exercises

- Add a rule to `validate_booking` (for example a maximum of 2 guests) and a test that blocks it.
- A cross-check against a real value, as in the memory guardrail (fare within a tolerance of the fare captured earlier in the session).
- Put the gate behind `strands.interventions` (`Deny` / `Guide`, listed in [docs/strands-harness-features.md](../../docs/strands-harness-features.md)) instead of `cancel_tool`.
