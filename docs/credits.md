# Can attendees get model credits? Verified findings and a plan

Short answer: **no verified way to give every attendee OpenAI credits was found.** Free or low-cost routes exist, but each has limits, and PyCon's guidance discourages tutorials that need paid or proprietary tools. The plan at the end works without any credits.

Method: I read the pages linked below with a web fetch while preparing this change. Pricing and programs change often, so re-check every link before you promise anything to attendees. "Not verified" means I could not find or read a source, not that the program does not exist.

## PyCon rule that frames the decision

The [PyCon US 2027 tutorial page](https://us.pycon.org/2027/speaking/tutorials/) lists things that make a tutorial less likely to be approved, including "the use of tools that cost money or are proprietary" and requiring attendees to install extra software ahead of time. It also defines the audience level this repository targets, "Some experience: some background knowledge/context is required". So credits would only be a convenience. The tutorial has to be completable without them.

## What I verified

| Source | What the page says | Use for this tutorial |
|--------|--------------------|-----------------------|
| [OpenAI for Startups](https://openai.com/business/why-openai/startups/) | Credits are unlocked "through eligible VC partners" for startups. | Not an attendee or event program. Does not fit |
| OpenAI event, education or hackathon credits | Not verified. No page found. The startup credits form URL I tried returned 404 | Ask OpenAI directly (DevRel or your account contact) if you want sponsored credits. Do not announce any until confirmed in writing |
| [OpenAI production best practices](https://developers.openai.com/api/docs/guides/production-best-practices) | Keep keys out of code and public repositories, use environment variables or a secret manager, set key expiry and rotate, set spend alerts and hard spend limits, use separate projects with their own limits | Rules for any shared key (see below) |
| [GitHub Models](https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models) | "As of July 30, 2026, GitHub Models has been fully retired." | **Do not use.** It was a free-tier option in older guides |
| [Google Gemini API pricing](https://aistudio.google.com/docs/pricing) | A free tier exists for some models; some models are marked as not available on the free tier. For free-tier use the page marks content as "used to improve our products" | Possible free option for attendees with their own Google account. Check data terms and per-model limits. Not wired into `get_model()` here |
| [Groq rate limits](https://console.groq.com/docs/rate-limits) | Limits apply per organization, not per user. The table shown is the base limit of the Developer plan (for example 30 requests per minute and 1K requests per day on `openai/gpt-oss-20b`) | I could not confirm a no-cost tier from this page. Per-organization limits matter for a shared key |
| [OpenRouter limits](https://openrouter.ai/docs/api-reference/limits) | Models with an ID ending in `:free` allow 20 requests per minute and 50 per day if you bought under 10 credits, 1000 per day with 10 or more. Extra accounts or keys do not raise limits, capacity is governed globally. A key can have its own credit limit | Works through `LLM_PROVIDER=openai_compatible`. The daily cap is too low for 30 people sharing one account, fine for one person trying a module |
| [Hugging Face Inference Providers pricing](https://huggingface.co/docs/inference-providers/pricing) | Free users get no monthly credits and must buy credits. PRO accounts get $2.00 per month, Team and Enterprise get $2.00 per seat. Pay as you go at provider rates | Not free for attendees. A Team plan is a possible sponsor route |
| [Together AI pricing](https://www.together.ai/pricing) | Per-token pricing by model; one model was listed as "Free" at the time I read it | No attendee credit program verified |
| Ollama (local) | Runs open models on the attendee's machine. See [open-models.md](open-models.md) | No account, key or cost. Needs a one-time model download |

Not verified: any hackathon or conference credit program for OpenAI or the providers above, and any free tier for Groq or Together. Do not state these as facts in the proposal or slides.

## Recommended plan

1. **Offline first.** Every module has an offline part that needs only Python. This is what PyCon asks for and it is what you can promise.
2. **Open-model fallback with Ollama** for the live parts (`LLM_PROVIDER=ollama`). This is the next phase: the path exists and earlier records ran on it, but the reworked modules have not been re-run on a laptop. When it is tested, prepare a local mirror or USB stick with the model files, because conference Wi-Fi may be under 1 Mbps per person. Small models loop and pick tools worse, but absolute token counts differ from OpenAI. Compare before and after on the same model.
3. **Bring your own key (optional).** Attendees who already have an OpenAI key put it in `.env` as `OPENAI_API_KEY`. State in the proposal that this is optional.
4. **Instructor demo on OpenAI.** Run the live comparisons yourself on your key and show the numbers, or show the saved records. The full 2026-12-14 evaluation used about 4.7 million measured tokens (see the last section); price it with the provider's current page. Check the current price page; the repo hard-codes no prices.
5. **Shared key only as a last resort**, and only if a sponsor provides it in writing. If you do:
   - Never put the key on a slide, in the repository, in chat history that gets archived, or on a printed handout.
   - Create a dedicated project key with an expiry date and a hard spend limit (OpenAI guide above), and revoke it right after the session.
   - Expect shared rate limits: provider limits apply per organization, so 30 attendees running notebooks at the same time can hit them. Stagger live runs or give each pair a separate key.
   - Anyone who sees the key can use it until you revoke it. Treat the key as already leaked after the session.
   - Handing out a key is not a substitute for a fallback. Keep Ollama ready.
6. **Sponsored credits.** If you want every attendee funded, ask a provider for event credits with written terms before you submit, and describe them in the proposal as optional.

## Honest status of the live paths

The reworked modules 00 to 08 were evaluated live on OpenAI `gpt-4o-mini` on 2026-12-14 under the evaluation standard (module 06 also on `gpt-4o`, module 07's large model is `gpt-4o`). Earlier runs on 2026-12-13 are exploratory. Records are in [validation-results/](validation-results/) and listed in [validation-plan.md](validation-plan.md). `tests/test_live_wiring.py` still runs a real Strands agent against a **fake local server**, so it proves plumbing only. Not run: the reworked modules on a laptop with Ollama.

Tokens of the 2026-12-14 evaluation records (MEASURED, provider-reported): 4,696,978 in total, of which 4,461,208 are `gpt-4o-mini` and 235,770 are `gpt-4o` (module 06 and module 07's large-model runs). Module 01 alone is 2,302,761. The LLM router's routing calls in module 07 report no usage and are not counted, and module 01's cost probe (about 150,000 tokens) is not in a record. The earlier 2026-12-13 runs used an estimated 1.5M `gpt-4o-mini` and 30k `gpt-4o` tokens on top. No bill was checked. Convert any record with your own prices using `scripts/tokens_to_cost.py`. Run each live notebook once with your own key or model and record your own numbers before you teach.
