# Teaching guide: 4 blocks, buffers and fallbacks

For anyone who teaches this material as a 3-hour hands-on session. The repository also works for self study: follow the same block order and skip the timing.

## Audience and pacing ("Some experience")

The target level is "some experience": some background knowledge is required. Attendees can write Python functions and classes and use a virtual environment, have called an LLM API with tool calling once, and know what a token is. They are not expected to know hooks, MCP or Strands. Consequences for delivery:

- Spend 3 minutes per idea and go to the offline experiment. Module 00 is a measurement refresher, not a lecture on tokens.
- Ask attendees to predict the measured result before each live run, then compare. Several results are negative (see "Say these out loud").
- Every module has a stretch exercise in its README for people who finish early. Fast attendees use it; you do not add content.
- The framing in every block: the harness (code around the model) makes agents more correct where code can do the counting, comparing and checking, and saves tokens when it also shrinks what the model reads. It costs tokens when it adds checks or polling. Correctness first, tokens second.

## Schedule: 4 blocks, 180 minutes of teaching

Plan a coffee break of 10 to 15 minutes outside the 180 minutes of teaching, after block B. Module order to follow: **00, 05, 01, 02, 09, 03, 08, 07, 04, 06**. Folder numbers do not change; the blocks define the order.

| Teaching time | Block | Min | Modules |
|------|-------|--:|---------|
| 0:00 to 0:30 | A. What a harness is and how to measure it | 30 | 00, 05, idea of 06 |
| 0:30 to 1:30 | B. Show the model less | 60 | 01, 02, 09 |
| | Break, 10 to 15 minutes (not counted in the 180) | | |
| 1:30 to 2:30 | C. Decide and check in code | 60 | 03, 08, 07, 04 as a short demo |
| 2:30 to 3:00 | D. Prove it and apply it | 30 | 06, then one technique on your own agent |

Split by activity: about 30% talk and discussion, 70% hands-on.

### Block A: What a harness is and how to measure it (30 min)

| Min | Activity | What attendees build |
|--:|----------|----------------------|
| 10 | [Module 00](../modules/00-setup-and-token-basics/): `check_setup.py`, notebook Parts A and B | A token count for their own prompt, JSON and stack trace, labelled ESTIMATE |
| 15 | [Module 05](../modules/05-observability-and-cost/): run naive, lean and cheapest, read the table | A cost report with MEASURED tokens and a correctness check on id AND price |
| 5 | Idea of [module 06](../modules/06-open-model-lab/): does a result survive a second model and sampling, and what the determinism record of module 05 does and does not show | Nothing yet; they run it in block D |

Cut if slow: skip the module 00 notebook Part B and show the saved output. Add if fast: run module 05 with `--runs 3`.

### Block B: Show the model less (60 min)

| Min | Activity | What attendees build |
|--:|----------|----------------------|
| 20 | [Module 01](../modules/01-context-overflow/): offline demo (Python counts 54 errors), the saved four-variant table, one live variant | A pointer or a selective tool so Python computes the answer. Exercise: `solutions/01_selective_summary.py` |
| 20 | [Module 02](../modules/02-tool-selection/): offline recall on tuned and held-out questions, then the hook live on three questions | A held-out recall test, and a view of the hook trading accuracy for tokens |
| 20 | [Module 09](../modules/09-graph-instead-of-guessing/): offline part (`offline_demo.py`, the graph against Python truth), the saved evaluation table, one live question | A new query template checked against Python ground truth. Exercise: `solutions/09_add_template.py` |

Block B was 01 (30) plus 02 (30). Module 09 takes 20 minutes, so 01 and 02 give back 10 each. Moved to the buffer or to reading at home: the module 01 Swarm notebook and the native `ContextOffloader` details (`test_native_pointer.py`), module 02 Part C beyond three questions, and module 02 exercise 5. Module 09 split: 4 minutes idea (vector RAG returns chunks, the model counts them), 6 minutes offline part (`python offline_demo.py 1`, then the `HotelStore` templates against the Python truth), 6 minutes reading the saved table and running one live question (the `count_filter` and `cities_without` cells of the notebook), 4 minutes exercise.

Cut if slow: skip the module 09 live cells and read the saved table (the record is the claim, a live question is one exploratory run), and show module 02 from its saved table only. Add if fast: module 02 exercise 5 (`EMBED_PROVIDER=openai`), the held-out set with `LLMDecisionToolHook`, and the module 09 `graph_cypher` variant: ask the room why a model-written query that parses can still be a wrong empty result.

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
| 15 | [Module 06](../modules/06-open-model-lab/): a second model (`LLM_MODEL=gpt-6.2-sol`) and `--temperature 0.7` on the module 05 trials, then `solutions/06_spread_report.py` on a record | A record for their own model and the per-variant summary of it. Determinism (5 repetitions per seed) comes from the module 05 record, not from module 06 |
| 15 | Apply one technique (pointer, selective tool, tool filter, gate, verifier) to their own agent or to a module scenario | One before and after number, MEASURED, with a correctness check |

Cut if slow: skip the second model and read the saved `gpt-4o` record. Add if fast: the stretch exercise of module 06 (a new variant in `local_tools.VARIANTS`).

Module READMEs state each module's full length (15 to 25 minutes). The block minutes above are what each module gets inside the 180; the module text says which parts are saved-record reading.

## Live runs: what to pre-record or pre-run

**Rule for the room.** A live demo in the room is a single exploratory run. Say so out loud ("one run, it teaches the mechanism, it is not a rate") and never read its numbers as a result. The slides quote only the `*_eval_*` records, which meet [evaluation-standard.md](evaluation-standard.md): k/n with a 95% Wilson interval, median tokens, and a paired verdict. If a live run disagrees with the record, show both and explain that one run is exploratory.

Run every live notebook once on your provider before the session. The executed notebooks keep their outputs as the fallback in the room. Do not run these live with the whole room:

| Run | Why pre-record | Fallback to show (evaluation record) |
|-----|----------------|------------------|
| Module 01, four variants | The naive variant can run to the output-token limit | [`module01 eval 20261214T003508Z`](validation-results/module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json) and the notebook outputs; determinism: [`module01 determinism 20261214T022110Z`](validation-results/module01_determinism_gpt-4o-mini_20261214T022110Z.json) |
| Module 02, `run_comparison.py` | 5 variants x 51 questions plus repeats | [`module02 eval 20261214T022709Z`](validation-results/module02_tool-selection_gpt-4o-mini_eval_20261214T022709Z.json) |
| Module 03, five variants | The loop length varies between trials | [`module03 eval 20261214T022451Z`](validation-results/module03_reasoning-loops_gpt-4o-mini_eval_20261214T022451Z.json) |
| Module 04, 3 variants on 5 scenarios | Jobs take 10 to 30 seconds of wall time, and the evaluation runs one trial at a time | [`module04 eval 20261214T022800Z`](validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json) |
| Module 08, six variants | 450 task runs | [`module08 eval 20261214T022408Z`](validation-results/module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json) |
| Module 09, four variants | 288 trials; needs `relate-db` | [`module09 eval 20261214T183539Z`](validation-results/module09_graph-instead-of-guessing_gpt-4o-mini_eval_20261214T183539Z.json) |
| Module 07, held-out routers and answers | 48 routing decisions per router, plus 72 agent runs on two models | [`module07 eval2 20261214T022138Z`](validation-results/module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json) |
| Module 06, second model | Needs `gpt-4o` access | [`module06 gpt-4o eval 20261214T004212Z`](validation-results/module06_second-model_gpt-4o_eval_20261214T004212Z.json), [`module06 gpt-4o-mini 0.7 eval 20261214T004453Z`](validation-results/module06_second-model_gpt-4o-mini_eval_20261214T004453Z.json); determinism (module 05): [`module05 determinism 20261214T022222Z`](validation-results/module05_determinism_gpt-4o-mini_20261214T022222Z.json) |

Good live candidates: `check_setup.py --live`, module 05 (three variants, one run each), and a single module 02 question. Budget a few cents per attendee on `gpt-4o-mini` for those (check the provider's price page; the repo hard-codes no prices).

### Evaluation budgets and runtimes

The full evaluations are for you, before the event, not for the room. Rerun them to check that your provider and model still give the same verdicts, and expect the numbers to differ a little (the records were measured on 2026-12-14). Token counts and the wall time of module 04 come from the records.

| Module | Evaluation | Measured tokens in the record | Runtime |
|:-:|---|--:|---|
| 01 | `modules/01-context-overflow/test_context_overflow.py` (4 variants x 30 trials) | 2,302,761, plus about 150,000 for the cost probe it runs first | not timed. The largest single evaluation; `--naive-sizes 100,200` or `--seeds 5` shrink it, but fewer than 30 trials per variant is exploratory |
| 01 | `LLM_TEMPERATURE=0.7 python run_determinism.py` (3 variants x 10 seeds x 5 repetitions, 150 runs) | 1,259,757 | not timed |
| 02 | `modules/02-tool-selection/run_comparison.py` (5 variants x 51 questions, 255 rows) and `--extend --repeat-all 2` (82 more rows, 337 in the record) | 466,441 in the record: 264,840 for the first 255 rows (a rerun of `run_comparison.py`) and 201,601 for the two repeats; agent calls only | not timed |
| 03 | `modules/03-reasoning-loops/eval_reasoning_loops.py --seeds 201-230 --reps 1 --workers 4` (150 trials) | 495,645 | about 15 minutes for 149 trials with 4 worker processes (module README; the record stores no wall time). The one trial that hit the recursion limit ran for more than 15 minutes by itself |
| 04 | `modules/04-mcp-async/eval_mcp_async.py --seeds 301-312 --reps 1` (156 trials) | 1,811,615 | 3,249.9 s sequential (about 54 minutes), stored in the record; sequential on purpose, timing is a metric |
| 05 | `modules/05-observability-and-cost/run_eval.py --seeds 12` (108 trials) | 208,842 | not timed |
| 05 | `LLM_TEMPERATURE=0.7 python run_determinism.py` (3 variants x 12 seeds x 5 repetitions, 180 runs) | 346,898 | not timed |
| 06 | the same `run_eval.py` with `--scenario module06_second-model` and `LLM_MODEL=gpt-6.2-sol`, or with `--temperature 0.7` (108 trials each) | 208,860 and 208,910 | not timed |
| 07 | `modules/07-decision-routing/run_heldout.py`, then `reanalyze_heldout.py` (72 agent runs plus 2 re-run answers, 48 held-out requests per router) | 55,459 answer tokens in the record (54,262 from the first run, the rest from the re-analysis); the LLM router's routing calls are not reported | not timed |
| 08 | `modules/08-validate-and-verify/run_eval.py --seeds 15` (450 task runs) | 240,910 | about 20 minutes (module README) |
| 09 | `modules/09-graph-instead-of-guessing/run_eval.py --seeds 12` (288 trials: 12 seeds x 6 questions x 4 variants; needs `relate-db`) | 566,152 | about 14 minutes sequential (file timestamps; the record stores no wall time) |

The token total of all records in use is in [results.md](results.md#token-budget-of-the-records). Modules 03, 04, 08 and 09 accept `--summarize <record>` or `--reanalyse <record>` (module 09 also `--regrade <record>`) to reprint or recompute a record without calling the model, and `scripts/restat.py` recomputes the paired statistics of any record. Time the "not timed" rows on your network when you rerun them and write the figure here.

## Say these out loud

These results are negative, partial or costly. Teach them as results from the evaluation records, not as footnotes. Quote each with its k/n and interval from the [results table](results.md).

- **Module 01: the native `ContextOffloader` did not help.** It was right in 0/30 and used more tokens than the naive variant (ratio 1.09). Python counting (pointer, selective tool) was right 30/30.
- **Module 02: top-k filters lost correctness on held-out questions.** Top-3 was right in 18/41 and top-5 in 21/41, against 38/41 with all 33 tools. The fallback (35/41, no detectable loss) saved fewer tokens (ratio 0.68) because, offline, it sent all 33 tools on 26 of 41 held-out questions. The typed decision (41/41) has no token verdict: its own call reports no usage.
- **Module 03: windows 3 and 6 did nothing detectable.** `LimitToolCounts` ended the loop (0/30 against 28/30, by construction: the cap makes more than 4 calls impossible) with fewer tokens (ratio 0.82) and no detectable change in correctness. The clear SUCCESS state also saved tokens (0.66) but 24/30 trials still looped.
- **Module 04 handles cost tokens.** 3.2x to 160x the blocking tool's tokens per scenario, 3.2x to 7.1x with `wait_seconds=10`; correctness was the same in all variants (12/12 per scenario, below the standard's 30 trials; 36/36 pooled). The handle returns control early but does not shorten the time to result: median per-trial ratio against the blocking tool 1.09 (1.05 to 1.10) with `wait_seconds=0` and 1.06 (1.03 to 1.07) with `wait_seconds=10`, pooled.
- **Module 05 and 06: the saving holds, and the correctness gain does not carry to `gpt-4o`.** Naive was 28/36 (62% to 88%) on `gpt-4o-mini` and 35/36 (86% to 100%) on `gpt-4o` (no detectable change in correctness); lean was 36/36 on both at about 0.12 of the tokens. On `gpt-4o-mini` the gain passes the trial-level McNemar (p = 0.008) and the seed-level sign test (7 / 0 / 5 seeds, p = 0.016). This is a token saving on `gpt-4o`, not evidence that a harness beats a bigger model.
- **Determinism is narrower than "more deterministic".** At temperature 0.7 with 5 repetitions per seed, the harness variants were right in every repetition on 10/10 seeds (module 01) and 12/12 seeds (module 05), naive on 0/10 and 6/12. The graded outcome repeating more often is not supported (p = 0.25): naive was already consistent, mostly by being consistently wrong.
- **Module 07: routing showed no detectable benefit.** The LLM router agreed with the labels on 26/48 requests, always large on 24/48 (by construction). Only the length rule (43/48) is above always large, with a threshold that was not blind. On capability, `gpt-4o-mini` failed where `gpt-4o` succeeded on 3 requests and the reverse never happened (p = 0.25). The labels were written for this tutorial and have not been independently labeled.
- **Module 08: the verifier costs tokens, and rules in the prompt are not a substitute.** Baseline 25/75, gate 45/75, gate + verifier 75/75 at 1.29x the baseline tokens. With the rules written in the prompt `gpt-4o-mini` saved 0 of 30 valid bookings: it was graded more correct (45/75) only because it refused every booking, and it compared dates wrongly (it read 2030-07-10 as before 2026-12-13).
- **Module 09: model-written Cypher gave back most of the graph's gain, and "NONE" is not proof of understanding.** The harness templates were right in 72/72 trials, vector RAG in 42/72 and model-written read-only Cypher in 54/72 at 1.32 times the template tokens. The vector agent answered NONE to every "which cities have none" question, so it was right only where the truth is NONE. The templates were written for the six question kinds, the embedder is a weak offline one and the data is synthetic.
- **The core claim is limited.** The harness moves counting, comparison and outcome checks into code. Where the model had to do those itself (modules 01, 05 and 08 on `gpt-4o-mini`) the best harness variants were right in every measured trial and the baseline was not; on `gpt-4o` (module 06) the baseline was already right in 35/36, and modules 02, 03, 04 and 07 show no correctness gain. It saves tokens when the code also shrinks what the model reads, and costs tokens when it adds checks or polling. It was tested on one vendor, one model family, mostly at temperature 0, with synthetic seeds.
- **Metered models.** To show what a saving is worth, run `python scripts/tokens_to_cost.py <record.json> --price-in X --price-out Y` with the provider's current prices (an estimate from measured tokens, not a bill).

## Connectivity plan (conference Wi-Fi can be under 1 Mbps per person)

1. Standard library only, no install beyond `pip install -e .`: `check_setup.py`, the `token_lab` helpers, `modules/01-context-overflow/offline_demo.py`, `modules/03-reasoning-loops/offline_demo.py` and the module 07 rule router.
2. **Module 04's offline demo needs `requirements.txt`** (its local MCP server imports `mcp`, which comes with `strands-agents`; the live part uses Strands), so it needs `pip install -r requirements.txt` like the notebooks. Ask attendees to install before the session, and keep a wheelhouse on a USB stick (`pip download -r requirements.txt -d wheels`, then `pip install --no-index --find-links wheels -r requirements.txt`; not tested here, build it per operating system) for those who did not.
3. Keys: the tested live path is OpenAI `gpt-6-luna`, which needs a key per person. Plan for attendees without a key to read the saved records and run the offline parts, and for you to run the live cells. Do not share one key across a room: it is billed to its owner and can be rate limited.
4. Open models (Ollama, `qwen2.5:3b`, 1.9 GB) are supported in code but have not been measured on a laptop with the current modules. Do not promise them in the room.
5. The Strands Decider E2B (10.3 GB) is optional for module 07 and never needed in the room: the rule router and the LLM router cover the module, and the saved decider record is in [validation-plan.md](validation-plan.md).
6. tiktoken downloads its vocabulary on first use; if offline, `count_tokens` falls back to chars / 4 and `counter_name()` says so.

## After the session

Attendees keep only the repository, so the executed notebooks and the saved records matter. Point them to [results.md](results.md) for every comparison and to [evaluation-standard.md](evaluation-standard.md) for how to repeat the method on their own agent.

## Before you teach

- [ ] `pip install -r requirements-dev.txt` and run `python -m pytest -q`.
- [ ] Run `python scripts/check_setup.py --live` on the room's network.
- [ ] Run each live notebook once on your chosen provider and keep your own numbers. The tables in the READMEs are from the 2026-12-14 evaluation records; model output varies, so do not quote a live run as a result.
- [ ] Quote on slides only non-superseded `*_eval_*` and `*_determinism_*` records. A claim of "A beats B" needs the evaluation standard (paired trials and an interval); a single live run is exploratory (module 06 and the determinism records of modules 01 and 05 show what repeated runs do).
- [ ] Practice the block C timings: it has four modules in 60 minutes.
- [ ] Rerun the long evaluations before the event (module 03 about 15 minutes, module 04 about 54 minutes, module 01 about 2.3M tokens, the two determinism runs about 1.3M and 0.35M tokens) and compare their verdicts with the records.
