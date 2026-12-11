# Instructor guide: 3-hour schedule, buffers and fallbacks

## Schedule

| Time | Block | Minutes | Format |
|------|-------|--------:|--------|
| 0:00 | [00 Setup and token basics](../modules/00-setup-and-token-basics/) | 20 | check-in, guided notebook |
| 0:20 | [01 Context overflow](../modules/01-context-overflow/) | 30 | idea, offline demo, live demo, exercise |
| 0:50 | [02 Tool selection](../modules/02-tool-selection/) | 25 | offline sweep, live check |
| 1:15 | Break | 10 | |
| 1:25 | [03 Reasoning loops](../modules/03-reasoning-loops/) | 25 | replay, live comparison, exercise |
| 1:50 | [04 MCP async](../modules/04-mcp-async/) | 20 | offline timing, live agent |
| 2:10 | [05 Semantic cache](../modules/05-semantic-cache/) | 25 | threshold sweep, exercise |
| 2:35 | [06 Cost report capstone](../modules/06-observability-and-cost/) | 25 | measured before/after |
| 3:00 | End | | |

Split by activity: about 30% talk and discussion, 70% hands-on (offline experiments, live runs, exercises).

## Buffers

- Running slow: skip the multi-agent notebook in Module 01 and the exercise in Module 04 (together about 15 minutes).
- Running fast: do the `--runs 3` variance run in Module 06 and the namespaced-cache exercise in Module 05.
- Module 01, 03 and 06 live runs each make a handful of model calls. Budget a few cents per attendee on `gpt-4o-mini` at current prices (check the provider's price page; the repo hard-codes no prices).

## Connectivity plan (conference Wi-Fi can be under 1 Mbps per person)

1. Every module has an OFFLINE part that needs only Python and `pip install -e .`. Attendees without a key or connection still complete the mechanics.
2. Open models via Ollama need one model download. Share a USB stick or local mirror with the model files for attendees who did not prepare.
3. The only mandatory install is the package itself (standard library only). `requirements.txt` adds the live-agent dependencies; do this before the session when possible.
4. tiktoken downloads its vocabulary on first use; if offline, `count_tokens` falls back to chars / 4 and `counter_name()` says so.

## Before you teach

- [ ] Run `pytest` and every `offline_demo.py`.
- [ ] Run each live notebook once on your chosen provider and keep your own numbers; do not quote numbers from the old READMEs as if they were this run.
- [ ] Repeat any claim of "A beats B" at least 3 times (`run_cost_report.py --runs 3`) and show the spread.
