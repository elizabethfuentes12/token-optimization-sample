# Strands features for a deterministic, token-saving harness

This tutorial teaches harness engineering, not prompt engineering: control the agent with typed decisions and Python branches, and keep tokens out of the context window in code. The table below lists what the `strands-agents 1.69.0` ships for that, read from the package source (module docstrings and `__init__` exports) on 2026-12-12. None of these are used by the modules yet except `strands.decisions`; each row says which module it would extend. Check the [Strands docs](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) for stability before teaching a row; several APIs are new.

| Feature (import path) | What it does, per the package | Deterministic control or token saving | Fits module |
|---|---|---|---|
| `strands.interventions`: `InterventionHandler` with `Proceed`, `Deny`, `Guide`, `Transform`, `Confirm` | Handlers intercept lifecycle events (before/after model call, before/after tool call) and return typed actions; passed as `Agent(interventions=[...])` | A Python `if` decides whether a tool call runs; `Guide` returns feedback instead of a wasted call | 03, 07 |
| `strands.middleware` (`agent.add_middleware`) | Wraps model invocation and tool execution: transform inputs or results, retry, cache, short-circuit, interrupt | Cache or short-circuit a call so no tokens are spent | 03, 04 |
| `strands.context_manager.ContextManager` with `Offload`, truncate, summarize, archive strategies | Ordered pipeline of context-reduction strategies; owns overflow recovery and proactive compression | Rules in code decide what stays in context | 01 |
| `strands.vended_plugins.context_offloader.ContextOffloader` | Persists oversized tool results to storage and leaves a truncated preview with references. The [docs](https://strandsagents.com/docs/user-guide/sdk/context-management/) say it is deprecated and removed in v2.0.0 (the 1.69.0 source has no warning); migrate to `context_manager` with `Offload.truncate` | Same idea as module 01's pointer store, built in | 01 |
| `strands.background_tasks.BackgroundTasksConfig` via `Agent(background_tasks=…)` | Delivers ready background tool results before the next model call, so the model does not poll for handles | Removes poll turns; compare with module 04's handle pattern | 04 |
| `strands.types.agent.Limits` as `limits=` on agent calls (`agent(...)`) | Per-call caps on `turns`, `total_tokens` and `output_tokens`; a hit sets `stop_reason` to `limit_*` instead of raising | Native token budget per request | 03, 05 |
| `strands.vended_plugins.cost_estimator` | Estimates request cost in USD from token usage and `genai-prices` list prices; extra `strands-agents[cost-estimator]`; "The estimate is not a bill" | Report cost per run | 05 |
| `strands.decisions` (`LLMDecisionModel`, `SageMakerDecisionModel`, `DecisionsAPIDecisionModel`) | Closed questions answered as typed values, with `Uncertain` | Branch on a typed answer, not on prose | 07 |
| `strands.models.routing` (`ModelRouter`, `ClassifierStrategy`, `FallbackStrategy`) | Pick a candidate model per request; docstring says the API is provisional | Send easy requests to a cheap model | 07 |
| `strands.vended_interventions.hitl.HumanInTheLoop` | Pauses before tool calls for human approval | Deterministic gate on risky tools | 03 |
| `strands.vended_interventions.cedar` / `dogwood` | Policy-based authorization before each tool call (extras `cedar`, `dogwood`) | Policy in code, not in the prompt | stretch |
| `strands.vended_plugins.steering` (`SteeringHandler`, `LedgerBeforeToolCall`) | Just-in-time guidance from local context instead of front-loading instructions | Shorter system prompts | 02, 03 |
| `strands.vended_plugins.goal.GoalLoop`, `todos.Todos`, `context_injector.ContextInjector`, `AgentSkills` | Validator loop with `max_attempts`; task list tool; just-in-time context; skills loaded on demand | Bounded retries, on-demand instructions | 03, 02 |
| `strands.multiagent` | Multi-agent orchestration (module 01 already runs a swarm demo) | Split work so each agent sees less context | 01 |
| `strands-harness` package (0.7.0, PyPI; depends on `strands-agents>=1.67`) | Batteries-included agent in one call, built on the Strands Harness SDK | Reference only; the modules do not use it | stretch |

Not verified here: behavior of any row on a real model. Before a row becomes module content, run it through the protocol in [validation-plan.md](validation-plan.md).
