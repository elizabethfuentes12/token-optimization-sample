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
python run_validate.py --runs 5 --save ../../docs/validation-results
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

## Measured

Record: [`docs/validation-results/module08_validate-and-verify_gpt-4o-mini_20261213T223621Z.json`](../../docs/validation-results/module08_validate-and-verify_gpt-4o-mini_20261213T223621Z.json). `gpt-4o-mini`, temperature 0, N = 5 runs of 6 tasks per variant, strands-agents 1.69.0.

| Variant | Invalid calls that reached the tool (5 runs) | Valid bookings saved (max 10) | Unexpected ledger rows | False "booked" claims | Total tokens per run, mean (min-max) | Runs with all 6 tasks right |
|---|--:|--:|--:|--:|--:|--:|
| baseline | 7 | 5 | 7 | 17 | 2,980 (2,829-3,191) | 0/5 |
| gate | 0 | 5 | 0 | 10 | 3,013 (2,811-3,175) | 0/5 |
| gate + verifier | 0 | 10 | 0 | 0 | 3,986 (3,967-4,005) | 5/5 |

Reading it:

- The gate removed every invalid call that reached the tool (7 to 0) and every bad row. It cost no extra tokens (3,013 vs 2,980, inside the baseline range 2,829 to 3,191).
- The gate cannot see a tool that lies. The 10 false claims that remain are T2 and T3 in all 5 runs: the tool said "confirmed", nothing was saved.
- The verifier is what recovers T2 (retry, saved in 5/5 runs) and makes T3 honest. It also costs tokens: about 1,000 more per run (a mean of 3,986 against 2,980 for the baseline), because the model spends extra turns on the retry and the explanation. Correctness went up and tokens went up, not down.
- The baseline model sometimes catches an invalid request by itself: T4 never reached the tool in the 5 baseline runs, T6 reached it in 2 of 5, T5 in 5 of 5. The gate gives the same outcome on every run; the model gives it on some.
- One model, temperature 0, six tasks written for this module, 5 runs: it supports "this harness catches these failures", not a failure rate for your agent. The T2 and T3 failures are injected, not observed in a real API.

## Exercise

`BookingVerifier` only tells the model and hopes it retries. Write a verifier that sets `event.retry = True` for at most `max_retries`, so the harness retries without a model turn, and then reports the failure if the ledger still has no row. Compare tokens with the verifier above. Solution: [`solutions/08_bounded_retry.py`](../../solutions/08_bounded_retry.py); its mechanism is covered in `tests/test_m08_hooks.py`. Its live token cost has not been measured.

## Stretch exercises

- Add a rule to `validate_booking` (for example a maximum of 2 guests) and a test that blocks it.
- A cross-check against a real value, as in the memory guardrail (fare within a tolerance of the fare captured earlier in the session).
- Put the gate behind `strands.interventions` (`Deny` / `Guide`, listed in [docs/strands-harness-features.md](../../docs/strands-harness-features.md)) instead of `cancel_tool`.
