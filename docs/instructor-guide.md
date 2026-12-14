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

Run every live notebook once on your provider before the session. The executed notebooks keep their outputs as the fallback in the room. Do not run these live with the whole room:

| Run | Why pre-record | Fallback to show |
|-----|----------------|------------------|
| Module 01, four variants N=3 | The naive variant can run to the output-token limit (two of three runs failed in the record) | [module01 record](validation-results/module01_context-overflow_gpt-4o-mini_20261213T223800Z.json) and the notebook outputs |
| Module 02, `run_comparison.py` | 57 requests per variant, three variants | [module02 record](validation-results/module02_tool-selection_gpt-4o-mini_20261213T231410Z.json) |
| Module 03, five scenarios, N=3 | Prices are seeded but the loop length varies from 4 to 8 calls | [module03 record](validation-results/module03_reasoning-loops_gpt-4o-mini_20261213T223953Z.json) |
| Module 04, 3 scenarios x 3 variants, N=3 (about 8 minutes) | Jobs take 10 to 30 seconds of wall time | [module04 record](validation-results/module04_mcp-async_gpt-4o-mini_20261213T225741Z.json) |
| Module 08, `run_validate.py --runs 5` | 15 agent runs of six tasks | [module08 record](validation-results/module08_validate-and-verify_gpt-4o-mini_20261213T223621Z.json) |
| Module 07, LLM router and branch | 72 decisions, plus six requests on two models | [routing](validation-results/module07_routing_gpt-4o-mini_20261213T223946Z.json), [branch](validation-results/module07_routing-branch_gpt-4o-mini_20261213T224146Z.json) |
| Module 06, second model | Needs `gpt-4o` access | [gpt-4o](validation-results/module06_second-model-spread_gpt-4o_20261213T223816Z.json), [gpt-4o-mini](validation-results/module06_second-model-spread_gpt-4o-mini_20261213T223738Z.json) |

Good live candidates: `check_setup.py --live`, module 05 (three variants, one run each), and a single module 02 question. Budget a few cents per attendee on `gpt-4o-mini` for those (check the provider's price page; the repo hard-codes no prices).

## Say these out loud

These results are negative, partial or costly. Teach them as results, not as footnotes:

- **Module 03: the debounce hook saved nothing.** Window 3 blocked 0 calls because the loop alternates two tools; window 6 blocked some calls and the mean tokens did not drop (2,343 against 2,380). Clear tool states (502 tokens, no hook) beat guarding. The hard limit capped cost and cut completeness to 1/3.
- **Module 04 costs tokens.** The handle gives a response in about 2 s, but every poll is a model turn (861 tokens blocking against 10,387 with `wait_seconds=0` on the `ok` scenario). `wait_seconds=10` brought it to 1,529. With `wait_seconds=0` the agent gave up on a hung job in 3 of 3 runs.
- **Module 08 costs tokens.** The gate is free; the verifier added about 1,000 tokens per run (3,986 against 2,980) and took the runs from 0/5 to 5/5 on all six tasks.
- **Module 07 saved nothing in the real branch.** The router sent all six requests to the large model. The labels are not owner-reviewed, and the rule router's 24/24 is a fit.
- **Module 02: the hook lost accuracy on held-out questions** (15/27 against 27/27 with all tools).
- **Module 01: the native `ContextOffloader` did not save tokens** on a question that needs every event.
- **The core claim is limited.** Python deciding or checking gave correct answers where the model reading or claiming did not (modules 01 and 08). The gpt-4o-mini against gpt-4o data in module 06 shows a token saving, not that a harness beats a bigger model.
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
- [ ] Run each live notebook once on your chosen provider and keep your own numbers. The tables in the READMEs are from 2026-12-13; model output varies, so do not quote them as this run.
- [ ] Repeat any claim of "A beats B" at least 3 times and show the spread (module 06).
- [ ] Practice the block C timings: it has four modules in 60 minutes.
