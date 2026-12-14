# Instructor guide: 4 blocks, buffers and fallbacks

## Audience and pacing ("Some experience")

The target level is PyCon's "Some experience: some background knowledge/context is required". Attendees can write Python functions and classes and use a virtual environment, have called an LLM API with tool calling once, and know what a token is. They are not expected to know hooks, MCP or Strands. Consequences for delivery:

- Spend 3 minutes per idea and go to the offline experiment. Module 00 is a measurement refresher, not a lecture on tokens.
- Ask attendees to predict the measured result before each live run, then compare. Several results are negative (see "Say these out loud").
- Every module has a stretch exercise in its README for people who finish early. Fast attendees use it; you do not add content.
- The framing in every block: the harness (code around the model) makes answers more deterministic, and saves tokens when it applies. Correctness first, tokens second.

## Schedule: 4 blocks, 180 minutes of teaching

The coffee break is outside the 3 hours (PyCon: "3 full hours plus a break"). Put it after block B. Module order to follow: **00, 05, 01, 02, 03, 08, 07, 04, 06**. Folder numbers do not change; the blocks define the order.

| Teaching time | Block | Min | Modules |
|------|-------|--:|---------|
| 0:00 to 0:30 | A. What a harness is and how to measure it | 30 | 00, 05, idea of 06 |
| 0:30 to 1:30 | B. Show the model less | 60 | 01, 02 |
| | Break, 10 to 15 minutes (not counted in the 180) | | |
| 1:30 to 2:30 | C. Decide and check in code | 60 | 03, 08, 07, 04 as a short demo |
| 2:30 to 3:00 | D. Prove it and apply it | 30 | 06, then one technique on your own agent |

Split by activity: about 30% talk and discussion, 70% hands-on.

### Block A: What a harness is and how to measure it (30 min)

| Min | Activity | What attendees build |
|--:|----------|----------------------|
| 10 | [Module 00](../modules/00-setup-and-token-basics/): `check_setup.py`, notebook Parts A and B | A token count for their own prompt, JSON and stack trace, labelled ESTIMATE |
| 15 | [Module 05](../modules/05-observability-and-cost/): run naive, lean and cheapest, read the table | A cost report with MEASURED tokens and a correctness check on id AND price |
| 5 | Idea of [module 06](../modules/06-open-model-lab/): what spread is and why `max(lean) < min(naive)` is the rule | Nothing yet; they run it in block D |

Cut if slow: skip the module 00 notebook Part B and show the saved output. Add if fast: run module 05 with `--runs 3`.

### Block B: Show the model less (60 min)

| Min | Activity | What attendees build |
|--:|----------|----------------------|
| 30 | [Module 01](../modules/01-context-overflow/): offline demo (Python counts 54 errors), four variants live, read the table | A pointer or a selective tool so Python computes the answer. Exercise: `solutions/01_selective_summary.py` |
| 30 | [Module 02](../modules/02-tool-selection/): offline recall on tuned and held-out questions, then the hook live | A held-out recall test, and a view of the hook trading accuracy for tokens |

Cut if slow: skip the Swarm notebook and the native `ContextOffloader` details (`test_native_pointer.py`) in module 01 (about 10 minutes), and run module 02 Part C on three questions only. Add if fast: module 02 exercise 5 (`EMBED_PROVIDER=openai`) and the held-out set with `LLMDecisionToolHook`.

### Block C: Decide and check in code (60 min)

| Min | Activity | What attendees build |
|--:|----------|----------------------|
| 15 | [Module 03](../modules/03-reasoning-loops/): replay the alternating trace offline, read the saved live table | The smallest `DebounceGuard` window that blocks the loop (exercise 1) |
| 20 | [Module 08](../modules/08-validate-and-verify/): offline validators and hooks (`pytest`), saved live run | A new rule in `validate_booking` with a test that blocks it |
| 15 | [Module 07](../modules/07-decision-routing/): rule router offline, saved LLM router and branch records | A confidence gate (`solutions/07_confidence_gate.py`) |
| 10 | [Module 04](../modules/04-mcp-async/) as a short demo: offline state machine, saved record | A poll budget on paper (exercise 1); the live run is shown, not run |

Cut if slow: show module 07 from the saved record only, and drop module 04 to a 5-minute reading of its table. Add if fast: the module 08 bounded-retry exercise (`solutions/08_bounded_retry.py`) and module 04 exercise 2 (timeout wrapper).

### Block D: Prove it and apply it (30 min)

| Min | Activity | What attendees build |
|--:|----------|----------------------|
| 15 | [Module 06](../modules/06-open-model-lab/): `--temperature 0.7` spread, then a second model (`LLM_MODEL=gpt-4o`), then `solutions/06_spread_report.py` | A record and a spread report for their own model |
| 15 | Apply one technique (pointer, selective tool, tool filter, gate, verifier) to their own agent or to a module scenario | One before and after number, MEASURED, with a correctness check |

Cut if slow: skip the second model and read the saved `gpt-4o` record. Add if fast: the stretch exercise of module 06 (a new variant in `local_tools.VARIANTS`).

Module READMEs state each module's full length (15 to 25 minutes). The block minutes above are what each module gets inside the 180; the module text says which parts are saved-record reading.

## Live runs: what to pre-record or pre-run

**Rule for the room.** A live demo in the room is a single exploratory run. Say so out loud ("one run, it teaches the mechanism, it is not a rate") and never read its numbers as a result. The slides quote only the `*_eval_*` records, which meet [evaluation-standard.md](evaluation-standard.md): k/n with a 95% Wilson interval, median tokens, and a paired verdict. If a live run disagrees with the record, show both and explain that one run is exploratory.

Run every live notebook once on your provider before the session. The executed notebooks keep their outputs as the fallback in the room. Do not run these live with the whole room:

| Run | Why pre-record | Fallback to show (evaluation record) |
|-----|----------------|------------------|
| Module 01, four variants | The naive variant can run to the output-token limit | [module01 eval record](validation-results/module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json) and the notebook outputs |
| Module 02, `run_comparison.py` | 5 variants x 51 questions | [module02 eval record](validation-results/module02_tool-selection_gpt-4o-mini_eval_20261214T003740Z.json) |
| Module 03, five variants | Prices are seeded but the loop length varies from 5 to 14 executed calls | [module03 eval record](validation-results/module03_reasoning-loops_gpt-4o-mini_eval_20261214T003630Z.json) |
| Module 04, 3 scenarios x 3 variants | Jobs take 10 to 30 seconds of wall time, and the evaluation runs one trial at a time | [module04 eval record](validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T004725Z.json) |
| Module 08, four variants | 240 agent runs | [module08 eval record](validation-results/module08_validate-and-verify_gpt-4o-mini_eval_20261214T003538Z.json) |
| Module 07, held-out routers and answers | 48 routing decisions per router, plus 72 agent runs on two models | [module07 eval record](validation-results/module07_routing_gpt-4o-mini_eval_20261214T004022Z.json) |
| Module 06, second model | Needs `gpt-4o` access | [gpt-4o](validation-results/module06_second-model_gpt-4o_eval_20261214T004212Z.json), [gpt-4o-mini at 0.7](validation-results/module06_second-model_gpt-4o-mini_eval_20261214T004453Z.json) |

Good live candidates: `check_setup.py --live`, module 05 (three variants, one run each), and a single module 02 question. Budget a few cents per attendee on `gpt-4o-mini` for those (check the provider's price page; the repo hard-codes no prices).

### Evaluation budgets and runtimes

The full evaluations are for you, before the event, not for the room. Rerun them to check that your provider and model still give the same verdicts, and expect the numbers to differ a little (the records were measured on 2026-12-14). Token counts below come from the records.

| Module | Evaluation | Measured tokens in the record | Runtime |
|:-:|---|--:|---|
| 01 | `modules/01-context-overflow/test_context_overflow.py` (4 variants x 30 trials) | 2,302,761 (about 2.3M), plus about 150,000 for the cost probe it runs first | The largest token bill of all modules. `--naive-sizes 100,200` or `--seeds 5` shrink it, but fewer than 30 trials per variant is exploratory |
| 02 | `modules/02-tool-selection/run_comparison.py` (5 variants x 51 questions) | 264,840 (agent calls only) | not timed |
| 03 | `modules/03-reasoning-loops/eval_reasoning_loops.py` (150 trials) | 453,270 | about 25 minutes with 4 worker processes |
| 04 | `modules/04-mcp-async/eval_mcp_async.py` (180 trials) | 842,420 | about 51 minutes, strictly sequential on purpose (timing is a metric) |
| 05 | `modules/05-observability-and-cost/run_eval.py --seeds 12` (108 trials) | 208,842 | not timed |
| 06 | the same `run_eval.py` with `LLM_MODEL=gpt-4o` or `--temperature 0.7` (108 trials each) | 208,860 and 208,910 | not timed |
| 07 | `modules/07-decision-routing/run_heldout.py` (72 agent runs, 48 held-out requests per router) | 54,262 answer tokens; the LLM router's routing calls are not reported | not timed |
| 08 | `modules/08-validate-and-verify/run_eval.py` (240 trials) | 152,813 | not timed |

Total of the records: about 4.70 million measured tokens. Modules 03 and 04 accept `--summarize <record>` to reprint a record without calling the model. Time the "not timed" rows on your network when you rerun them and write the figure here.

## Say these out loud

These results are negative, partial or costly. Teach them as results from the evaluation records, not as footnotes. Quote each with its k/n and interval from the README table.

- **Module 01: the native `ContextOffloader` did not help.** It was right in 0/30 and used more tokens than the naive variant (ratio 1.13). Python counting (pointer, selective tool) was right 30/30.
- **Module 02: top-k filters lost correctness on held-out questions.** Top-3 was right in 18/41 and top-5 in 21/41, against 38/41 with all 33 tools. The fallback (35/41) and the typed decision (41/41) kept correctness; the typed decision's own call reports no usage, so its token cost is unknown.
- **Module 03: window 3 did nothing and clear tool states did nothing on this task.** Window 6 had fewer loops (22/27 against 30/30) and used more tokens (ratio 1.17). `LimitToolCounts` ended the loop (0/30) with fewer tokens (ratio 0.672) and no detectable change in correctness.
- **Module 04 costs tokens and, with `wait_seconds=0`, correctness.** 41/60 against 60/60 for the blocking tool, at about 11.7x the tokens. `wait_seconds=10` was 60/60 at 1.78x the tokens. The handle returns control early; the result does not arrive sooner.
- **Module 05 and 06: the saving holds, the correctness gain does not carry to `gpt-4o`.** Naive was 28/36 on `gpt-4o-mini` and 35/36 on `gpt-4o` (no detectable change in correctness); lean was 36/36 on both at about 0.12 of the tokens. This is a token saving, not evidence that a harness beats a bigger model.
- **Module 07: routing showed no benefit here.** On 48 held-out requests the LLM router was right 26/48, the length rule 43/48, the keyword rule 35/48 and always large 24/48, and routing saved no measurable tokens. The labels were written by the assistant and the owner has not reviewed them.
- **Module 08: the verifier costs tokens.** Baseline 19/60, gate 36/60, gate + verifier 60/60. The gate costs no tokens; gate + verifier used a mean of 1.27 times the baseline tokens.
- **The core claim is limited.** The harness improved correctness where the model had to count, compare or report outcomes it could not see (modules 01, 05, 08). It was tested on one vendor, one model family, temperature 0, with synthetic seeds.
- **Metered models.** To show what a saving is worth, run `python scripts/tokens_to_cost.py <record.json> --price-in X --price-out Y` with the provider's current prices (an estimate from measured tokens, not a bill).

## Connectivity plan (conference Wi-Fi can be under 1 Mbps per person)

1. Standard library only, no install beyond `pip install -e .`: `check_setup.py`, the `token_lab` helpers, `modules/01-context-overflow/offline_demo.py`, `modules/03-reasoning-loops/offline_demo.py` and the module 07 rule router.
2. **Module 04's offline demo needs `requirements.txt`** (its local MCP server imports `mcp`, which comes with `strands-agents`; the live part uses Strands), so it needs `pip install -r requirements.txt` like the notebooks. Ask attendees to install before the session, and keep a wheelhouse on a USB stick (`pip download -r requirements.txt -d wheels`, then `pip install --no-index --find-links wheels -r requirements.txt`; not tested here, build it per operating system) for those who did not.
3. Credits and keys: no credits are confirmed (see [credits.md](credits.md)). The tested live path is OpenAI `gpt-4o-mini`. Plan for most attendees to read the saved records and run the offline parts, and for you to run the live cells. Do not hand out a shared key unless you have read the shared-key caveats in credits.md.
4. Open models (Ollama, `qwen2.5:3b`, 1.9 GB) are the next phase and are NOT re-tested on a laptop with the reworked modules. Do not promise them in the room.
5. The Strands Decider E2B (10.3 GB) is optional for module 07 and never needed in the room: the rule router and the LLM router cover the module, and the saved decider record is in [validation-plan.md](validation-plan.md).
6. tiktoken downloads its vocabulary on first use; if offline, `count_tokens` falls back to chars / 4 and `counter_name()` says so.

## Recording

PyCon US 2027 tutorials are not recorded (see [pycon-notes.md](pycon-notes.md)). Attendees keep only the repository, so the executed notebooks and the saved records matter.

## Before you teach

- [ ] `pip install -r requirements-dev.txt` and run `python -m pytest -q`.
- [ ] Run `python scripts/check_setup.py --live` on the room's network.
- [ ] Run each live notebook once on your chosen provider and keep your own numbers. The tables in the READMEs are from the 2026-12-14 evaluation records; model output varies, so do not quote a live run as a result.
- [ ] Quote on slides only `*_eval_*` records. A claim of "A beats B" needs the evaluation standard (paired trials and an interval); a single live run is exploratory (module 06 shows the spread).
- [ ] Practice the block C timings: it has four modules in 60 minutes.
- [ ] Rerun the long evaluations before the event (module 03 about 25 minutes, module 04 about 51 minutes, module 01 about 2.3M tokens) and compare their verdicts with the records.
