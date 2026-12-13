# Instructor guide: 3-hour schedule, buffers and fallbacks

## Audience and pacing (advanced)

The target audience is advanced (PyCon option "Advance experience"). Attendees are expected to know Python, async, virtual environments and LLM tool calling. Consequences for delivery:

- Keep each idea segment to about 3 minutes and go straight to the offline experiment. Do not explain what a token or a context window is.
- Every module has a stretch exercise in its README for people who finish early. Fast attendees use it, you do not extend the module.
- Invite disagreement: ask attendees to predict the measured result before each live run, then compare.
- The 180-minute total and the schedule below do not change.

## Schedule

| Time | Block | Minutes | Format |
|------|-------|--------:|--------|
| 0:00 | [00 Setup and token basics](../modules/00-setup-and-token-basics/) | 15 | check-in, guided notebook |
| 0:15 | [01 Context overflow](../modules/01-context-overflow/) | 25 | idea, offline demo, live demo, exercise |
| 0:40 | [02 Tool selection](../modules/02-tool-selection/) | 25 | offline sweep, live check |
| 1:05 | Break | 10 | |
| 1:15 | [03 Reasoning loops](../modules/03-reasoning-loops/) | 25 | replay, live comparison, exercise |
| 1:40 | [04 MCP async](../modules/04-mcp-async/) | 20 | offline timing, live agent |
| 2:00 | [05 Cost report capstone](../modules/05-observability-and-cost/) | 20 | measured before/after |
| 2:20 | [06 Open-model benchmarking lab](../modules/06-open-model-lab/) | 20 | N runs, record, read the spread |
| 2:40 | [07 Decision routing](../modules/07-decision-routing/) | 20 | rule router offline, decider or small model, confidence gate |
| 3:00 | End | | |

Split by activity: about 30% talk and discussion, 70% hands-on (offline experiments, live runs, exercises).

## Buffers

- Running slow: skip the multi-agent notebook in Module 01 and the exercise in Module 04 (together about 15 minutes). In Module 07 show the saved decider record instead of loading the model live.
- Running fast: do the `--runs 3` variance run in Module 05 and the second-model exercise in Module 06.
- Fast room: assign the stretch exercises instead of adding content.
- Module 01, 03, 05, 06 and 07 live runs each make a handful of model calls. Budget a few cents per attendee on `gpt-4o-mini` at current prices (check the provider's price page; the repo hard-codes no prices).

## Connectivity plan (conference Wi-Fi can be under 1 Mbps per person)

1. Every module has an OFFLINE part that needs only Python and `pip install -e .`. Attendees without a key or connection still complete the mechanics.
2. Credits and keys: no credits are confirmed (see [credits.md](credits.md)). Do not hand out a shared key unless you have read the shared-key caveats there.
3. Open models via Ollama need one model download (`qwen2.5:3b` is 1.9 GB). The optional Strands Decider E2B for module 07 is 10.3 GB. Share a USB stick or local mirror with both for attendees who did not prepare; module 07 falls back to the offline rule router or to the Ollama model.
4. The only mandatory install is the package itself (standard library only). `requirements.txt` adds the live-agent dependencies; do this before the session when possible.
5. tiktoken downloads its vocabulary on first use; if offline, `count_tokens` falls back to chars / 4 and `counter_name()` says so.

## Before you teach

Modules 00 to 07 have been run on real open models (mostly `qwen2.5:3b`, some `qwen2.5:7b`), on a CPU sandbox that was also busy with other jobs. Records and caveats are in [validation-plan.md](validation-plan.md). Teach only what was measured, and say out loud the results that are negative or partial:

- **Module 03 is partial.** The reasoning loop did not reproduce on `qwen2.5:3b` (2 calls, hook blocked 0), so there is no measured saving. Show the hook mechanism with `pytest tests/test_hooks_mechanism.py` (a scripted fake model that repeats a call) and label it a mechanism test. Invite attendees to find a model or prompt that really loops.
- **Module 04 saves time, not tokens.** The handle pattern cut tool blocking from 15 s to 0.01 s but used about 4.5x more tokens in our runs because the agent polls.
- **Module 01 needs a bigger Ollama context.** Start the server with `OLLAMA_CONTEXT_LENGTH=32768`; at the 4096 default the naive prompt is truncated and the comparison is not clean.
- **The core claim is limited.** "A well-built harness can matter more than a bigger model" is supported for modules 05 and 06 (3B with the harness correct 5/5, 7B without it 0/5, with a context-truncation caveat) and for module 02 (same right-tool count, 6.7x fewer input tokens). "Model size does not matter" is not supported: one model family, few scenarios, no larger models.
- **Live runs on CPU are slow.** On the busy sandbox one naive module 01 run took about 15 minutes and a single model call in module 03 about 100 seconds. In a room, pre-run the live cells and show the saved records; do not plan on N=5 live. Rows are now saved after every run in module 06, so a stopped run keeps its data.
- **Metered models.** Open models have no token price. To show what a saving is worth on a paid API, run `python scripts/tokens_to_cost.py <record.json> --price-in X --price-out Y` with the provider's current prices (an estimate from measured tokens, not a measured bill).

- [ ] Run `pytest` and every `offline_demo.py`.
- [ ] Run each live notebook once on your chosen provider and keep your own numbers; do not quote numbers from the old READMEs as if they were this run.
- [ ] Repeat any claim of "A beats B" at least 3 times (`run_cost_report.py --runs 3`) and show the spread.
