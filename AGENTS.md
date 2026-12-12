# AGENTS.md

## What this is

A 3-hour PyCon-style tutorial repository on token economics for Python AI agents. It consolidates the author's public repositories (see `docs/sources.md`) into 7 modules. Each module has an offline part (pure Python, no key) and a live part (real agent, OpenAI by default, open models optional).

## Structure

```text
src/token_lab/   llm.py (get_model, provider config), tokens.py (count_tokens, usage_from_result, TokenLedger),
                 pointer_store.py, debounce.py, embeddings.py, tool_select.py, bench.py (validation records)
modules/NN-*/    README.md, offline_demo.py or notebook Part A, live notebook/script, exercise
                 01, 03, 04 keep original files plus DEEP_DIVE.md (original README); 02, 05, 06 are new code (05 = cost report, 06 = open-model lab)
solutions/       exercise solutions, covered by tests/test_solutions.py
tests/           offline pytest suite; fake_openai_server.py + test_live_wiring.py (wiring smoke test, needs strands-agents, skipped otherwise)
scripts/check_setup.py   setup check, --live makes one model call
docs/            open-models.md, validation-plan.md, validation-results/, credits.md, instructor-guide.md, sources.md, pycon-notes.md, images/
```

## Commands

```bash
pip install -e .                    # offline helpers, standard library only
pip install -r requirements.txt     # live demos (strands-agents[openai], mcp<2, jupyter, tiktoken)
python scripts/check_setup.py [--live]
pytest                              # offline, about 1 s (pythonpath=src, no install needed)
cd modules/01-context-overflow && python offline_demo.py
cd modules/04-mcp-async && python offline_demo.py     # about 30 s, local MCP server
```

Live notebooks and scripts must be run from inside their module directory (they import sibling files).

## Environment variables (see `.env.example`; never commit `.env`)

`LLM_PROVIDER` (openai default, ollama, vllm, llamacpp, hf, openai_compatible, bedrock), `LLM_MODEL`, `LLM_BASE_URL`, `LLM_API_KEY` or `OPENAI_API_KEY`, `LLM_TEMPERATURE` (default 0), `EMBED_PROVIDER`, `EMBED_MODEL`, `EMBED_BASE_URL`, `PRICE_IN_PER_MTOK`, `PRICE_OUT_PER_MTOK`.

## Audience and key handling

- Audience is ADVANCED (confirmed by the user). Assume solid Python, async, and prior LLM tool-calling. Do not add basics; add stretch exercises instead. Total stays 180 minutes.
- `OPENAI_API_KEY` is read from the environment or `.env` (`token_lab.llm.load_env`, real env vars win). `.env` is git-ignored; `.env.example` holds only a placeholder, which counts as missing. `check_setup.py` reports a missing key clearly and never prints it. Never commit, log or show a key.
- Credits: none confirmed. See `docs/credits.md` before promising any to attendees. GitHub Models is retired.

## Conventions and gotchas

- All model construction goes through `token_lab.get_model()`. Do not hard-code `OpenAIModel` in modules.
- MEASURED (provider usage) and ESTIMATED (`count_tokens`) numbers must be labelled and never mixed.
- Never write a measured result into prose unless a run produced it. READMEs state what to measure, not invented outcomes. Numbers inside `DEEP_DIVE.md` and `docs/images` are the author's earlier runs.
- `mcp` is pinned `<2`: module 04 imports `mcp.server.FastMCP`, which is not available in mcp 2.x.
- PyCon rules shaped the design: no mandatory paid tools, no large pre-installs, offline-capable. Keep every new module's offline part working with only the standard library.
- PyCon rejects LLM-written proposals. Do not generate proposal text in this repo.
- Notebooks: tool table in cell 0, print token usage, run real before/after comparisons, no invented numbers.
- Style: no em dashes in prose, inclusive language, TRK params (`?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el`) on AWS, Strands and Kiro links in READMEs.
- License MIT-0, `Copyright Amazon`; keep LICENSE, CONTRIBUTING and CODE_OF_CONDUCT.

## Current state

Offline parts and `pytest` (22 tests, 21 without strands installed) verified. `tests/test_live_wiring.py` runs a real Strands agent against a FAKE local server, so it proves wiring (`get_model`, tool round trip, usage read, key header) and nothing about real model behavior. Only the module 05 scenario was run on a real model (qwen2.5:3b, Ollama 0.40.22, N=5; record in `docs/validation-results/`). Other live parts are NOT run: follow `docs/validation-plan.md`, record with `modules/06-open-model-lab/benchmark.py`, and never write numbers that no record supports. Open questions are listed in `docs/pycon-notes.md`.

Recent change: the semantic cache module was removed because its source repo depends on AWS architecture (Valkey/DynamoDB). Cost report is now module 05; new module 06 is an open-model benchmarking lab (`token_lab.bench`). Timings: 20/30/25/25/20/25/25 + 10 min break = 180. Branch `add-amazon-ergo-option` added an optional Amazon Ergo section to `docs/open-models.md` (verified facts only, 1.1T/55B active, 626 GB smallest checkpoint, so instructor demo only), an empty row in `docs/validation-plan.md`, an `.env.example` comment and a vendor-perception note in `docs/pycon-notes.md`; no Ergo run has been done and tool-calling support, Bedrock model id and regions are unverified. No required path uses AWS; Bedrock is only an optional `LLM_PROVIDER`.
