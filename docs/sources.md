# Sources and attribution

All source repositories are by Elizabeth Fuentes (elizabethfuentes12), MIT-0 licensed. Content was reviewed from her public GitHub repositories and adapted for this tutorial.

| Module | Adapted from | What was kept | What changed |
|--------|--------------|---------------|--------------|
| 01 Context overflow | [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws) `01-context-overflow-demo` | tools, tests, notebooks, swarm demo, README as DEEP_DIVE | model from `get_model()`, offline demo added |
| 02 Tool selection | [why-agents-fail-sample-for-amazon-agentcore](https://github.com/elizabethfuentes12/why-agents-fail-sample-for-amazon-agentcore) `02-semantic-tools-demo` | the 33 tool descriptions, the SemanticToolHook idea | rewritten without Bedrock, Neo4j or FAISS |
| 03 Reasoning loops | [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws) `03-reasoning-loops-demo` | tools, hooks, tests, notebook | model from `get_model()`, offline replay added |
| 04 MCP async | [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws) `02-mcp-timeout-demo` | MCP server, tests, notebook | model from `get_model()`, offline timing added; `mcp<2` pin |
| 05 Cost report | [observability-for-agents-sample-for-aws](https://github.com/elizabethfuentes12/observability-for-agents-sample-for-aws) `01-agent-metrics`, [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws) | `result.metrics` approach, ledger idea | local deterministic tools replace the Duffel API |
| 07 Decision routing | scenarios from modules 01 to 05 (so from the repos above); [strands-decider](https://github.com/strands-labs/strands-decider) (Apache-2.0) and its [E2B v2 model card](https://huggingface.co/StrandsAgents/strands-decider-E2B-gemma4-v2-2611) | the routing use case from the model card | new code: three routers, labeled set, confidence gate |
| 06 Open-model lab | [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws) | the variance-first measurement idea | new harness (`token_lab.bench`), reuses module 05 scenario |

## Related repositories to point attendees to

- [stop-ai-agents-losing-memory-sample-for-aws](https://github.com/elizabethfuentes12/stop-ai-agents-losing-memory-sample-for-aws): memory types (key-value, vector, graph, selective).
- [resilient-agent-harness-sample-for-aws](https://github.com/elizabethfuentes12/resilient-agent-harness-sample-for-aws): hooks and gates for resilient agents.
- [why-agents-fail-sample-for-amazon-agentcore](https://github.com/elizabethfuentes12/why-agents-fail-sample-for-amazon-agentcore): Graph-RAG, multi-agent validation, guardrails.
- [stop-ai-agent-hallucinations-workshop](https://github.com/elizabethfuentes12/stop-ai-agent-hallucinations-workshop): workshop version of the hallucination demos.

## Research referenced

- IBM Research, [Solving Context Window Overflow in AI Agents](https://arxiv.org/html/2511.22729v1) (Module 01).
- Octopus, [Resilient AI Agents With MCP](https://octopus.com/blog/resilient-ai-agents-with-mcp) (Module 04).

## Model and SDK references (read 2026-12-12)

- [Decision models in the Strands SDK](https://strandsagents.com/docs/user-guide/sdk/decision-models/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) and [Strands Decider overview](https://strandsagents.com/docs/labs/strands-decider/overview/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).
- Model cards: [E2B v2](https://huggingface.co/StrandsAgents/strands-decider-E2B-gemma4-v2-2611), [E4B v2](https://huggingface.co/StrandsAgents/strands-decider-E4B-gemma4-v2-2611), [26B-A4B v2](https://huggingface.co/StrandsAgents/strands-decider-26B-A4B-gemma4-v2-2611), [E2B v1](https://huggingface.co/StrandsAgents/strands-decider-E2B-gemma4-v1-2610).
- Laptop model sizes: Ollama library pages for [qwen2.5](https://ollama.com/library/qwen2.5/tags), [llama3.2](https://ollama.com/library/llama3.2/tags), [gemma4](https://ollama.com/library/gemma4/tags).
- Strands features for the harness: installed `strands-agents 1.69.0` source, summarized in [strands-harness-features.md](strands-harness-features.md).
- Amazon Ergo license: [LICENSE.md](https://huggingface.co/Amazon-FMR/Ergo/blob/main/LICENSE.md) (optional note in open-models.md only).
