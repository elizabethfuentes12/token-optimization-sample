# AGENTS.md

## What this is

A 3-hour PyCon-style tutorial repository on token economics for Python AI agents. It consolidates the author's public repositories (see `docs/sources.md`) into 8 modules (00 to 07). Framing: build a harness that controls agents deterministically in code and saves tokens, not better prompts. Each module has an offline part (pure Python, no key) and a live part (real agent, OpenAI by default, open models optional).

## Structure

```text
src/token_lab/   llm.py (get_model, provider config), tokens.py (count_tokens, usage_from_result, TokenLedger),
                 pointer_store.py, debounce.py, embeddings.py, tool_select.py, bench.py (validation records)
modules/NN-*/    README.md, offline_demo.py or notebook Part A, live notebook/script, exercise
                 01, 03, 04 keep original files plus DEEP_DIVE.md (original README); 02, 05, 06, 07 are new code (05 = cost report, 06 = open-model lab, 07 = decision routing: scenarios.py labeled set, routers.py rule/llm/decider, run_routing.py)
solutions/       exercise solutions, covered by tests/test_solutions.py and tests/test_routing.py (07_confidence_gate.py)
tests/           offline pytest suite; fake_openai_server.py + test_live_wiring.py (wiring smoke test, needs strands-agents, skipped otherwise)
scripts/check_setup.py   setup check, --live makes one model call
docs/            open-models.md (laptop model tiers, Strands Decider, short Ergo note), strands-harness-features.md, validation-plan.md, validation-results/, credits.md, instructor-guide.md, sources.md, pycon-notes.md, images/
```

## Commands

```bash
pip install -e .                    # offline helpers, standard library only
pip install -r requirements.txt     # live demos (strands-agents[openai], mcp<2, jupyter, tiktoken)
python scripts/check_setup.py [--live]
pytest                              # offline, about 1 s (pythonpath=src, no install needed)
cd modules/01-context-overflow && python offline_demo.py
cd modules/04-mcp-async && python offline_demo.py     # about 30 s, local MCP server
cd modules/07-decision-routing && python run_routing.py   # offline rule router; --routers llm,decider for live (decider: pip install strands-decider, 10.3 GB download)
```

Live notebooks and scripts must be run from inside their module directory (they import sibling files).

## Environment variables (see `.env.example`; never commit `.env`)

`LLM_PROVIDER` (openai default, ollama, vllm, llamacpp, hf, openai_compatible, bedrock), `LLM_MODEL`, `LLM_BASE_URL`, `LLM_API_KEY` or `OPENAI_API_KEY`, `LLM_TEMPERATURE` (default 0), `EMBED_PROVIDER`, `EMBED_MODEL`, `EMBED_BASE_URL`, `PRICE_IN_PER_MTOK`, `PRICE_OUT_PER_MTOK`, `DECIDER_MODEL` (module 07, repo id or local folder).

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

Offline parts and `pytest` (26 tests, 25 pass and 1 skipped without strands installed) verified. `tests/test_live_wiring.py` runs a real Strands agent against a FAKE local server, so it proves wiring only. Real-model runs, all on a CPU sandbox (8 vCPU Xeon 8488C, 30 GB RAM, no GPU, not a laptop): module 05 (qwen2.5:3b, Ollama 0.40.22, N=5) and module 07 routing (Strands Decider E2B v2 rev eca68159 on CPU, and LLMDecisionModel on qwen2.5:3b, N=3 x 24 requests). Records in `docs/validation-results/`, summary in `docs/validation-plan.md`. Other live parts are NOT run; never write numbers that no record supports. Open questions are in `docs/pycon-notes.md`.

Model policy: laptop-runnable models are the recommended path for live content; `qwen2.5:3b` is the Ollama default in `token_lab.llm` (was `llama3.2`). OpenAI `gpt-4o-mini` stays the default external provider. Laptop tier sizes in `docs/open-models.md` come from Ollama tag pages and model cards; only qwen2.5:3b and decider E2B were measured. Amazon Ergo is only a short license-quoted note (usable, 626 GB, not for laptops) and is in no default or recommended path. The decider E2B is optional (10.3 GB); module 07 falls back to the rule router or an Ollama model.

Gotchas: `LLMDecisionModel` on Ollama returned no usage (token column 0, no claim). In a sandboxed shell, a backgrounded `ollama serve` dies when the command ends; start it in the same command as the run. The 07 labels are not owner-reviewed. The 07 rule router was tuned on the labels, so its 24/24 is not a result.

Timings: 15/25/25/25/20/20/20/20 + 10 min break = 180 (branch `laptop-models-and-strands-decider`). Earlier: semantic cache module removed (AWS-dependent), module 05 cost report, module 06 open-model lab. No required path uses AWS; Bedrock is only an optional `LLM_PROVIDER`.
