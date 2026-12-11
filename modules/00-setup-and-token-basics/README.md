# Module 00: Setup and token basics

**Time: 20 minutes** (5 min check-in and key or model check, 10 min measurement notebook, 5 min discussion; token basics are a quick refresher, not a lecture)

## Prerequisites (advanced audience)

Python 3.10+, virtual environments, and having used an LLM API. Skim the notebook Part A on your own if you already know tokenization.

## You will learn

- What a token is and why the same text costs different amounts in different formats.
- Why input cost grows with the sum of all prefixes, not with the last message.
- How to point every later module at OpenAI, a local open model, or another provider with environment variables only.

## Do this

```bash
python scripts/check_setup.py          # offline checks, no key needed
python scripts/check_setup.py --live   # also makes one tiny model call (needs OPENAI_API_KEY in .env or a local model)
```

Then open `00_token_basics.ipynb`. Parts A and B are offline. Part C needs a provider.

## Helpers used

| Helper | What it does | Key behavior |
|--------|--------------|--------------|
| `count_tokens` | Estimates tokens before a call | tiktoken if available, otherwise chars / 4. Always labelled an estimate |
| `usage_from_result` | Reads provider-reported usage | MEASURED value from `result.metrics` |
| `get_model` | Builds the model from `.env` | OpenAI default, open models through `LLM_PROVIDER` |

## Exercise

Paste one of your own prompts, a JSON payload and a stack trace into Part A. Rank them by tokens per character. Which surprised you?

## Facilitator note

If a participant has no key and no local model, they can finish Parts A and B of every module, which cover the mechanics offline.

## Stretch exercise (for fast finishers)

Compare `count_tokens` estimates with provider MEASURED usage for the same prompt. How large is the gap, and why does it differ for JSON versus prose?
