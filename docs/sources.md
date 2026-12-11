# Sources and attribution

All source repositories are by Elizabeth Fuentes (elizabethfuentes12), MIT-0 licensed. Content was reviewed from her public GitHub repositories and adapted for this tutorial.

| Module | Adapted from | What was kept | What changed |
|--------|--------------|---------------|--------------|
| 01 Context overflow | [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws) `01-context-overflow-demo` | tools, tests, notebooks, swarm demo, README as DEEP_DIVE | model from `get_model()`, offline demo added |
| 02 Tool selection | [why-agents-fail-sample-for-amazon-agentcore](https://github.com/elizabethfuentes12/why-agents-fail-sample-for-amazon-agentcore) `02-semantic-tools-demo` | the 33 tool descriptions, the SemanticToolHook idea | rewritten without Bedrock, Neo4j or FAISS |
| 03 Reasoning loops | [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws) `03-reasoning-loops-demo` | tools, hooks, tests, notebook | model from `get_model()`, offline replay added |
| 04 MCP async | [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws) `02-mcp-timeout-demo` | MCP server, tests, notebook | model from `get_model()`, offline timing added; `mcp<2` pin |
| 05 Cost report | [observability-for-agents-sample-for-aws](https://github.com/elizabethfuentes12/observability-for-agents-sample-for-aws) `01-agent-metrics`, [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws) | `result.metrics` approach, ledger idea | local deterministic tools replace the Duffel API |
| 06 Open-model lab | [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws) | the variance-first measurement idea | new harness (`token_lab.bench`), reuses module 05 scenario |

## Related repositories to point attendees to

- [stop-ai-agents-losing-memory-sample-for-aws](https://github.com/elizabethfuentes12/stop-ai-agents-losing-memory-sample-for-aws): memory types (key-value, vector, graph, selective).
- [resilient-agent-harness-sample-for-aws](https://github.com/elizabethfuentes12/resilient-agent-harness-sample-for-aws): hooks and gates for resilient agents.
- [why-agents-fail-sample-for-amazon-agentcore](https://github.com/elizabethfuentes12/why-agents-fail-sample-for-amazon-agentcore): Graph-RAG, multi-agent validation, guardrails.
- [stop-ai-agent-hallucinations-workshop](https://github.com/elizabethfuentes12/stop-ai-agent-hallucinations-workshop): workshop version of the hallucination demos.

## Research referenced

- IBM Research, [Solving Context Window Overflow in AI Agents](https://arxiv.org/html/2511.22729v1) (Module 01).
- Octopus, [Resilient AI Agents With MCP](https://octopus.com/blog/resilient-ai-agents-with-mcp) (Module 04).
