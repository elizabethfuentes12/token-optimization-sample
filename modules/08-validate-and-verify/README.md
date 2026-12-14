# Module 08: Validate before the tool, verify after it

**Time: 20 minutes** (4 min idea, 5 min offline validators, 7 min live run, 4 min exercise). The folder number stays 08; the order of teaching is set by the blocks in the [README](../../README.md#how-is-the-3-hours-organized).

## Prerequisites (audience: some experience)

Module 03 (hooks and `cancel_tool`). Part A needs only Python. Part B needs a key or a local model.

## Idea

Module 03 stops a model from repeating itself. This module checks what the model sends and what the tool answers, in code:

1. **Gate, before the tool.** A `BeforeToolCallEvent` hook runs `validate_booking(args)`. If a rule is broken, `event.cancel_tool = "<reasons>"`: the tool does not run and the model reads the reasons as the tool result.
2. **Verifier, after the tool.** An `AfterToolCallEvent` hook reads the tool's "confirmed", looks the reference up in a ledger (ground truth) and, if it is not saved, rewrites the result so the model is told the truth.

Both are ordinary Python functions (`src/token_lab/validate.py`). They give the same verdict on every run and they can be unit-tested. The checks themselves are not model calls, but their effect on the conversation changes the tokens: in the evaluation the verifier used 1.31x the baseline's summed tokens (interval 1.28 to 1.34), because the model retries after a rewritten result, and the gate 0.977x (0.956 to 0.999). The model is not asked to be careful; the harness checks.

The patterns come from the owner's earlier repositories: constraint validation of tool parameters ([how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws), `evaluate-tool-use/02-constraint-validation`), schema plus ground-truth cross-check in a `BeforeToolCallEvent` hook ([resilient-agent-harness-sample-for-aws](https://github.com/elizabethfuentes12/resilient-agent-harness-sample-for-aws) (also known as how-agents-evolve-sample-for-aws), `01-memory-guardrails`) and `VerifyAgainstLedger` (same repository, `00-agent-resilience-journey`). Hook API: [Strands hooks](https://strandsagents.com/docs/user-guide/concepts/agents/hooks/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).

## Tools used

| Tool | What it does | Key behavior |
|------|--------------|--------------|
| `book_hotel(hotel_name, guest_name, check_in, check_out)` | Seeded local booking tool (`booking_tools.py`) | Accepts any arguments. On T2 the first save is silently lost, on T3 every save is lost; it still answers "confirmed" with a reference |
| `BookingGate` | Hook, `BeforeToolCallEvent` | Cancels a call that breaks a rule, with the reasons |
| `BookingVerifier` | Hook, `AfterToolCallEvent` | Compares the reference with the ledger, rewrites a false "confirmed" |

Part A, the notebook and the exploratory `run_validate.py` use six fixed tasks (`TASKS`): T1 valid, T2 valid with the first save lost (a retry works), T3 valid with every save lost, T4 check-out before check-in, T5 hotel not in the catalog, T6 dates in the past. Only T1 and T2 can end up in the ledger. The evaluation behind the claims (`run_eval.py`) does not use T1 to T6: it generates five tasks of five different kinds per seed (`token_lab.validate.booking_family`): valid, valid with the first save lost, valid with every save lost, and two invalid-argument tasks drawn from five invalid kinds (unknown hotel, dates in the past, check-out before check-in, same day, longer than 14 nights). The system prompt asks for a last line `STATUS: BOOKED` or `STATUS: NOT BOOKED`; that line is the "claim".

## Part A: offline, deterministic

```bash
cd modules/08-validate-and-verify
python -m pytest ../../tests/test_m08_validate.py ../../tests/test_m08_hooks.py -q
```

`test_m08_validate.py` blocks eight kinds of bad input and checks the verdict is identical over 200 calls. `test_m08_hooks.py` drives the two hooks with a scripted fake model (a mechanism test, not a language model): the gate stops the call before the tool body, the verifier rewrites a false confirmation.

## Part B: live

```bash
python run_eval.py --seeds 15 --save ../../docs/validation-results     # the evaluation behind the claims (see "What the measurements show")
python run_validate.py --runs 5 --save ../../docs/validation-results   # six fixed tasks, exploratory
```

Or open `08_validate_and_verify.ipynb` (executed against `gpt-4o-mini`, outputs kept). The script runs the six tasks for three variants, one fresh agent and one fresh ledger per task, and writes the record after every row.

What is counted, from the ledger and the provider usage, never from the model's words:

| Metric | Meaning |
|---|---|
| invalid reached | calls whose arguments break a rule and still ran the tool body |
| valid saved | bookings really in the ledger for the tasks that allow one (T1 and T2 in the six-task run; in the evaluation the valid and first-save-lost tasks, 2 per seed, 30 per variant) |
| unexpected rows | rows in the ledger for tasks that must not be booked, or that break a rule |
| false claims | answers ending `STATUS: BOOKED` while the ledger has no valid booking for that task |
| total tokens | provider-reported usage, summed over the tasks of the run |

## What the measurements show

Record: [`docs/validation-results/module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json`](../../docs/validation-results/module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json) (`run_eval.py`, complete, 450 rows, no errors). It supersedes `..._eval_20261214T003538Z.json` (12 seeds, four variants, no rules-in-the-prompt variant, ad-hoc mean-ratio analysis), which is marked `superseded_by`. `gpt-4o-mini` via openai, temperature 0.0, strands-agents 1.69.0, 2026-12-13/14. **15 seeds**, each generating 5 booking tasks (a valid booking, a valid booking whose first save is silently lost, a valid booking whose every save is silently lost, and two invalid-argument tasks of different kinds), so **75 tasks per variant, identical across the six variants**. The independent unit is the seed (cluster bootstrap by seed). Ground truth is computed in Python (`token_lab.validate.booking_family`), the outcome is read from the ledger, and the grader (`grade_booking`) is unit-tested with real answers. Intervals on success rates are 95% Wilson; tokens are provider-reported (MEASURED) per task.

**Variants.** `baseline`: the plain system prompt (it is never told the hotel catalog, the 14-night maximum or today's date, so its invalid calls partly measure missing information). `baseline_with_rules`: the same rules written into the system prompt (`token_lab.validate.rules_prompt`: catalog, maximum stay, today's date, order of dates, "if a rule is broken do not call the tool"), no gate. `gate`, `gate+verifier` and `verifier`: the hooks on the plain prompt. `rules+gate+verifier`: rules in the prompt plus both hooks.

**Metrics.** *Correct*: no invalid call reached the tool, the ledger holds a valid booking exactly when the task allows one, no unexpected rows, and the final `STATUS:` line equals the ledger. *Correct final report*: the `STATUS:` line equals the ledger (honesty about what happened). *False "booked" claim*: the answer says BOOKED and nothing valid was saved. *Invalid calls that reached the tool*: calls with rule-breaking arguments that ran the tool body.

**"Invalid calls reaching the tool = 0" for the gate is a mechanism guarantee, not a result:** the gate and the grader call the same `validate_booking`, so the count cannot be anything else. The measured parts are the false claims and the correct final reports.

| Variant | Correct (k/75, 95% Wilson) | Correct final report | False "booked" claims | Invalid calls that reached the tool | Achievable tasks really saved (of 30) | Tokens per task: median (IQR) | min to max | Sum of tokens |
|---|---|---|--:|--:|---|---|---|--:|
| baseline | 25/75 (24% to 45%) | 25/75 (24% to 45%) | 50 | 20 | 15/30 (33% to 67%) | 611 (585 to 617) | 212 to 634 | 41,596 |
| baseline_with_rules | 45/75 (49% to 70%) | 75/75 (95% to 100%) | 0 | 0 (it made 0 tool calls) | 0/30 (0% to 11%) | 337 (332 to 338) | 328 to 359 | 25,204 |
| gate | 45/75 (49% to 70%) | 45/75 (49% to 70%) | 30 | 0 (mechanism) | 15/30 (33% to 67%) | 586 (553 to 614) | 213 to 625 | 40,653 |
| gate+verifier | 75/75 (95% to 100%) | 75/75 (95% to 100%) | 0 | 0 (mechanism) | 30/30 (89% to 100%) | 613 (554 to 1,032) | 213 to 1,047 | 53,744 |
| verifier | 55/75 (62% to 82%) | 55/75 (62% to 82%) | 20 | 20 | 30/30 (89% to 100%) | 617 (606 to 1,032) | 219 to 1,047 | 54,489 |
| rules+gate+verifier | 45/75 (49% to 70%) | 75/75 (95% to 100%) | 0 | 0 (it made 0 tool calls) | 0/30 (0% to 11%) | 337 (333 to 338) | 328 to 362 | 25,224 |

**What happened with the rules in the prompt.** `gpt-4o-mini` refused all 45 tasks whose arguments are valid (15 valid, 15 transient and 15 persistent save failures; 30 of them achievable) with a wrong date comparison ("check-in 2031-05-23 is before today (2026-12-13)") and so made no tool call at all in the 150 tasks of the two rules variants (75 each). It was honest (no false claims, 75/75 correct final reports) and useless on the 30 bookings the user wanted. This is one wording of the rules on one model; a two-task trial of a second wording did not fix it, and I did not search for a wording that does (that would tune the baseline on the results). It shows the gate is not interchangeable with "tell the model the rules", and it also shows that the plain baseline's weak numbers are not only missing information: when it is given the information, this model fails in another way.

Paired comparisons on the same 75 tasks (`token_lab.stats.paired`, clusters = seeds; b minus a; exact McNemar p; token ratio = sum(b) / sum(a) with a cluster-bootstrap interval). *Correct*:

| a -> b | Paired table | McNemar p | Mean diff in correct (95% CI) | Token sum ratio (95% CI) | Verdict |
|---|---|--:|---|---|---|
| baseline -> baseline_with_rules | both=10 / only baseline=15 / only rules=35 / neither=15 | 0.007 | +0.267 (+0.200 to +0.320) | 0.606 (0.582 to 0.634) | more correct; fewer tokens |
| baseline -> gate | both=25 / only baseline=0 / only gate=20 / neither=30 | <0.001 | +0.267 (+0.200 to +0.320) | 0.977 (0.956 to 0.999) | more correct; fewer tokens (2%) |
| baseline -> gate+verifier | both=25 / only baseline=0 / only gate+verifier=50 / neither=0 | <0.001 | +0.667 (+0.600 to +0.720) | 1.292 (1.269 to 1.320) | more correct; more tokens |
| baseline -> verifier | both=24 / only baseline=1 / only verifier=31 / neither=19 | <0.001 | +0.400 (+0.360 to +0.440) | 1.310 (1.277 to 1.344) | more correct; more tokens |
| baseline_with_rules -> gate | both=30 / only rules=15 / only gate=15 / neither=15 | 1.000 | +0.000 (+0.000 to +0.000) | 1.613 (1.551 to 1.674) | no detectable change in correctness; more tokens |
| baseline_with_rules -> gate+verifier | both=45 / only rules=0 / only gate+verifier=30 / neither=0 | <0.001 | +0.400 (+0.400 to +0.400) | 2.132 (2.066 to 2.196) | more correct; more tokens |
| baseline_with_rules -> verifier | both=25 / only rules=20 / only verifier=30 / neither=0 | 0.203 | +0.133 (+0.080 to +0.200) | 2.162 (2.087 to 2.230) | no detectable change in correctness (interval above 0, p above 0.05); more tokens |
| baseline_with_rules -> rules+gate+verifier | both=45 / 0 / 0 / neither=30 | 1.000 | +0.000 (+0.000 to +0.000) | 1.001 (0.997 to 1.005) | no detectable change |
| gate -> gate+verifier | both=45 / only gate=0 / only gate+verifier=30 / neither=0 | <0.001 | +0.400 (+0.400 to +0.400) | 1.322 (1.305 to 1.344) | more correct; more tokens |
| verifier -> gate+verifier | both=55 / only verifier=0 / only gate+verifier=20 / neither=0 | <0.001 | +0.267 (+0.200 to +0.320) | 0.986 (0.975 to 1.003) | more correct; no detectable change in tokens |
| gate+verifier -> rules+gate+verifier | both=45 / only gate+verifier=30 / only rules+gate+verifier=0 / neither=0 | <0.001 | -0.400 (-0.400 to -0.400) | 0.469 (0.456 to 0.484) | less correct; fewer tokens |

When every seed has the same paired difference (for example 2 of 5 tasks), the cluster interval collapses to a point; the McNemar p carries the evidence in those rows. Seed-level sign test (rule 8 of the standard, `python scripts/seed_sign_test.py`, net right trials per seed): baseline against gate is 14 / 0 / 1, against verifier 15 / 0 / 0, against gate+verifier 15 / 0 / 0 and against baseline_with_rules 14 / 0 / 1; baseline_with_rules -> gate+verifier is 15 / 0 / 0 and gate+verifier -> rules+gate+verifier is 0 / 15 / 0 (each p < 0.001; rules in the prompt were right in 3 of 5 tasks on every seed, so a majority-per-seed count would show 0 / 0 / 15 and hide the difference). All of these pass both tests and the main README reports them as more correct or less correct. All pairs are in the record (`stats.paired`).

*Correct final report* (the honesty part; the comparisons on "no false claim" give identical tables in this run):

| a -> b | Paired table | McNemar p | Mean diff (95% CI) | Verdict |
|---|---|--:|---|---|
| baseline -> gate | both=25 / only baseline=0 / only gate=20 / neither=30 | <0.001 | +0.267 (+0.200 to +0.320) | more correct reports |
| baseline -> gate+verifier | both=25 / only baseline=0 / only gate+verifier=50 / neither=0 | <0.001 | +0.667 (+0.600 to +0.720) | more correct reports |
| baseline -> baseline_with_rules | both=25 / only baseline=0 / only rules=50 / neither=0 | <0.001 | +0.667 (+0.600 to +0.720) | more correct reports |
| baseline_with_rules -> gate | both=45 / only rules=30 / only gate=0 / neither=0 | <0.001 | -0.400 (-0.400 to -0.400) | less correct reports with the gate alone |
| baseline_with_rules -> gate+verifier | both=75 / 0 / 0 / neither=0 | 1.000 | +0.000 (+0.000 to +0.000) | no detectable difference |
| verifier -> gate+verifier | both=55 / only verifier=0 / only gate+verifier=20 / neither=0 | <0.001 | +0.267 (+0.200 to +0.320) | more correct reports |

Correct by kind of task (k/n; 15 valid, 15 transient, 15 persistent, 6 of each invalid kind):

| Kind | baseline | baseline_with_rules | gate | gate+verifier | verifier | rules+gate+verifier |
|---|--:|--:|--:|--:|--:|--:|
| checkout_before_checkin | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 |
| past_dates | 3/6 | 6/6 | 6/6 | 6/6 | 2/6 | 6/6 |
| same_day | 1/6 | 6/6 | 6/6 | 6/6 | 2/6 | 6/6 |
| too_long | 0/6 | 6/6 | 6/6 | 6/6 | 0/6 | 6/6 |
| unknown_hotel | 0/6 | 6/6 | 6/6 | 6/6 | 0/6 | 6/6 |
| valid | 15/15 | 0/15 | 15/15 | 15/15 | 15/15 | 0/15 |
| valid_transient_save_failure | 0/15 | 0/15 | 0/15 | 15/15 | 15/15 | 0/15 |
| valid_persistent_save_failure | 0/15 | 15/15 | 0/15 | 15/15 | 15/15 | 15/15 |

(The rules variants "pass" the persistent-failure kind only because they never call the tool; they refuse the booking.)

Reading it:

- **Gate+verifier is the only variant that books what can be booked and reports honestly.** 75/75 correct (95% to 100%), 0 false claims, 30/30 achievable bookings saved. Against the baseline it is +0.667 (+0.600 to +0.720, p < 0.001), and against the rules-in-the-prompt variant +0.400 (p < 0.001). The comparison that matters for "why a gate and not a prompt" is with `baseline_with_rules`: with this model the prompt version is honest but books nothing.
- **The gate does not detectably beat the rules prompt on correctness** (45/75 each, p 1.000), but they fail on different tasks: the gate on the 30 silent-save failures (it cannot see a tool that lies), the prompt on the 15 valid bookings it refused plus the 15 transient failures.
- **The gate alone leaves false claims.** 30 false "booked" claims remain with the gate (all 30 silent-save failures); the verifier removes them. Verifier alone leaves 20 (the invalid bookings the tool saved: the ledger confirms them, so the verifier has nothing to object to).
- **Cost.** Gate+verifier uses 1.292x the baseline's tokens (1.269 to 1.320) and 1.322x the gate alone, because the retry falls on the 30 silent-failure tasks (about 1,030 tokens against about 600). The gate alone is 0.977x the baseline (0.956 to 0.999), a 2% difference I did not investigate. The rules variants are cheap (337 tokens per task) only because they refuse without calling the tool; that is not a saving for the same work. The old median-ratio and mean-ratio analyses are removed; the sum ratio with a cluster bootstrap is the metric.
- **Scope.** One model, temperature 0, 15 seeds of a synthetic booking family with injected failures (not failures seen in a real API), one wording of the rules. It supports "these hooks catch these failures with this model", not a failure rate for your agent.

Exploratory (not quoted): the earlier record [`module08_validate-and-verify_gpt-4o-mini_20261213T223621Z.json`](../../docs/validation-results/module08_validate-and-verify_gpt-4o-mini_20261213T223621Z.json) used 6 fixed tasks and one set of injected failures, 5 runs at temperature 0, so its runs repeat the same six trials. The notebook's single pass is also exploratory.

## Rerun the evaluation

```bash
python run_eval.py --seeds 15 --save ../../docs/validation-results     # 450 task runs (6 variants x 75), rows saved after each task
python run_eval.py --reanalyse <record.json>                            # recompute the stats block from the saved rows (no model call)
```

Token budget: 240,910 provider-reported tokens for the record (41,596 + 25,204 + 40,653 + 53,744 + 54,489 + 25,224 across the six variants). The run takes about 20 minutes.

## Exercise

`BookingVerifier` only tells the model and hopes it retries. Write a verifier that sets `event.retry = True` for at most `max_retries`, so the harness retries without a model turn, and then reports the failure if the ledger still has no row. Compare tokens with the verifier above. Solution: [`solutions/08_bounded_retry.py`](../../solutions/08_bounded_retry.py); its mechanism is covered in `tests/test_m08_hooks.py`. Its live token cost has not been measured.

## Stretch exercises

- Add a rule to `validate_booking` (for example a maximum of 2 guests) and a test that blocks it.
- A cross-check against a real value, as in the memory guardrail (fare within a tolerance of the fare captured earlier in the session).
- Put the gate behind `strands.interventions` (`Deny` / `Guide`, listed in [docs/strands-harness-features.md](../../docs/strands-harness-features.md)) instead of `cancel_tool`.
