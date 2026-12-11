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
| 0:00 | [00 Setup and token basics](../modules/00-setup-and-token-basics/) | 20 | check-in, guided notebook |
| 0:20 | [01 Context overflow](../modules/01-context-overflow/) | 30 | idea, offline demo, live demo, exercise |
| 0:50 | [02 Tool selection](../modules/02-tool-selection/) | 25 | offline sweep, live check |
| 1:15 | Break | 10 | |
| 1:25 | [03 Reasoning loops](../modules/03-reasoning-loops/) | 25 | replay, live comparison, exercise |
| 1:50 | [04 MCP async](../modules/04-mcp-async/) | 20 | offline timing, live agent |
| 2:10 | [05 Cost report capstone](../modules/05-observability-and-cost/) | 25 | measured before/after |
| 2:35 | [06 Open-model benchmarking lab](../modules/06-open-model-lab/) | 25 | N runs, record, read the spread |
| 3:00 | End | | |

Split by activity: about 30% talk and discussion, 70% hands-on (offline experiments, live runs, exercises).

## Buffers

- Running slow: skip the multi-agent notebook in Module 01 and the exercise in Module 04 (together about 15 minutes).
- Running fast: do the `--runs 3` variance run in Module 05 and the second-model exercise in Module 06.
- Fast room: assign the stretch exercises instead of adding content.
- Module 01, 03, 05 and 06 live runs each make a handful of model calls. Budget a few cents per attendee on `gpt-4o-mini` at current prices (check the provider's price page; the repo hard-codes no prices).

## Connectivity plan (conference Wi-Fi can be under 1 Mbps per person)

1. Every module has an OFFLINE part that needs only Python and `pip install -e .`. Attendees without a key or connection still complete the mechanics.
2. Credits and keys: no credits are confirmed (see [credits.md](credits.md)). Do not hand out a shared key unless you have read the shared-key caveats there.
3. Open models via Ollama need one model download. Share a USB stick or local mirror with the model files for attendees who did not prepare.
4. The only mandatory install is the package itself (standard library only). `requirements.txt` adds the live-agent dependencies; do this before the session when possible.
5. tiktoken downloads its vocabulary on first use; if offline, `count_tokens` falls back to chars / 4 and `counter_name()` says so.

## Before you teach

Only the module 05 scenario has been run on a real model (one small open model). Follow [validation-plan.md](validation-plan.md) first and teach only what you measured.

- [ ] Run `pytest` and every `offline_demo.py`.
- [ ] Run each live notebook once on your chosen provider and keep your own numbers; do not quote numbers from the old READMEs as if they were this run.
- [ ] Repeat any claim of "A beats B" at least 3 times (`run_cost_report.py --runs 3`) and show the spread.
