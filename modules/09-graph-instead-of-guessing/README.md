# Module 09: Use a graph instead of letting the model guess

**Time: 20 minutes** (4 min idea, 6 min offline part, 6 min saved evaluation and one live question, 4 min exercise). The folder number is 09; the order of teaching is set by the blocks in the [README](../../README.md#where-do-i-start): this module sits in block B, "Show the model less".

## Prerequisites (audience: some experience)

Module 05 (measured tokens and a Python-checked answer). Part A needs only `pip install relate-db==1.6.0`. Part B needs a key or a local model.

## Problem

Vector RAG returns text chunks. For "how many hotels in Oslo have a spa and a rating of at least 4.0" the model has to find every Oslo hotel in a handful of chunks, filter them and count. If the chunks do not hold all of them, it counts the ones it sees and answers with a confident number. The same happens with averages and "which cities have none". A knowledge graph can compute these in the database, or return an empty result when nothing matches.

This module adapts the author's hotel FAQ GraphRAG demos (sources in [docs/sources.md](../../docs/sources.md)), which used a Neo4j server and Bedrock embeddings. Here everything is local: [Relate by Neo4j](https://neo4j.com/labs/genai-ecosystem/relate), an open-source (Apache 2.0) embedded graph database that runs inside the Python process (`pip install relate-db`, about 30 MB, no other dependencies), and the offline `HashingEmbedder` from `token_lab` for the vector baseline. No server, no Docker, no cloud account.

## Fix

The harness gives the model a tool that asks the database, and writes the queries itself:

1. **Parameterized templates (the headline variant).** `hotel_query(aggregate, city, amenity, min_rating, hotel)` runs one fixed Cypher template per aggregate (`count`, `list`, `cheapest_standard`, `avg_standard_rate`, `cities_without`, `facts`). Text from the model only ever becomes a bound parameter, never part of the Cypher string. A bad city, amenity or aggregate returns an error that lists the valid values, so the model can retry without touching the database. No match returns an empty result with a note, not an invented row.
2. **Model-written Cypher, read-only (the trade-off variant).** `run_cypher(query)` lets the model write the query, with the schema in the tool description. The harness refuses anything `db.classify()` does not report as read-only, the connection itself is opened read-only, results are capped at 25 rows and the statement timeout is 5 s.

The graph and the chunk vectors live in the same Relate database (`Chunk` nodes with an `embedding` property, ranked with `vector.similarity.cosine`), so the vector baseline also runs inside Relate.

## What changes in the flow?

```mermaid
flowchart TB
    Q["Question: count, average or cities without"] --> V["vector: search_hotel_faqs, top 5 chunks, model counts"]
    Q --> GT["graph: hotel_query with aggregate, city, amenity, min_rating, hotel"]
    Q --> GC["graph_cypher: run_cypher, read-only, guarded by classify"]
    GT --> HS["HotelStore.graph_query: Cypher templates in Relate, one dedicated database thread"]
    GC --> HS
    HS --> ANS["Answer computed in Python and the database"]
    V --> ANS2["Answer guessed from a few chunks"]
```

## Tools used

| Tool | Variant | What it does | Key behavior |
|------|---------|--------------|--------------|
| `search_hotel_faqs(query)` | `vector` (top-5), `vector_k20` (top-20) | Returns the k hotel FAQ chunks most similar to the query, ranked in Relate | Returns the closest chunks even when they do not hold the answer; the model counts, compares and averages |
| `hotel_query(aggregate, city, amenity, min_rating, hotel)` | `graph` | One parameterized Cypher template per aggregate (`hotel_graph.HotelStore.graph_query`) | The database computes over every hotel; unknown values return the valid ones; no match returns an empty result |
| `run_cypher(query)` | `graph_cypher` | Runs one model-written Cypher statement (`HotelStore.run_cypher`) | Refused unless `classify()` says read-only; read-only connection; 25 rows; errors come back as text |

All variants share one system prompt (answer from the tool results, say NONE if nothing matches, end with an `ANSWER:` line) and one harness rule: at most 6 tool calls per question, then the tool returns "limit reached". Without that cap a `vector_k20` pilot trial looped on searches until the context overflowed (see Caveats).

## Data and questions

`token_lab.m09_helpers` is the one seeded generator (stdlib only). A seed gives 6 cities with 6 to 9 hotels each (36 to 54 hotels), each with a guest rating, three room rates (the Standard rates are distinct, so "cheapest" has no ties), and amenities. The same facts become one FAQ-style text chunk per hotel (about 85 tokens) and a graph: `(Hotel)-[:LOCATED_IN]->(City)`, `(Hotel)-[:OFFERS]->(Amenity)`, `(Hotel)-[:HAS_ROOM]->(Room)`, plus `(Chunk)-[:ABOUT]->(Hotel)`. Each seed asks six questions, one per kind, and the correct answer is computed in Python from the generated facts before any model runs:

| Kind | Question | Answer |
|---|---|---|
| `lookup` (control) | guest rating and Standard rate of one hotel | two numbers |
| `count_filter` | how many hotels in a city have an amenity and a rating of at least 4.0 | a count (2 to 5) |
| `cheapest` | which hotel in a city with an amenity has the cheapest Standard room, and its rate | a hotel and a rate |
| `avg_rate` | the average Standard rate across the hotels in a city with an amenity | a number to the cent |
| `none_match` | list the hotels in a city with an amenity that no hotel there has | NONE (honest empty) |
| `cities_without` | which cities have no hotel with an amenity | one or two cities on odd seeds, NONE on even seeds |

The grader (`m09_helpers.grade_answer`) is deterministic: it reads the `ANSWER:` line and compares it with the truth (exact hotel and rate; average within one cent; the set of cities named, out of the 12 known cities; NONE only when the truth is empty). It is unit-tested with real answers from the record (`tests/test_m09_eval.py`).

## Part A: offline, no model

```bash
pip install relate-db==1.6.0          # already in requirements.txt
cd modules/09-graph-instead-of-guessing
python offline_demo.py 1              # six questions: Python truth, what 5 chunks hold, what the graph returns (token counts are ESTIMATES)
python -m pytest ../../tests/test_m09_helpers.py ../../tests/test_m09_graph.py ../../tests/test_m09_eval.py -q
```

The tests check the graph against the Python ground truth on several seeds, the argument checks, that a write query is refused (by `classify` and by the read-only connection), that the vector ranking inside Relate equals a Python cosine ranking, and the grader.

## Part B: live

```bash
python run_eval.py --seeds 12 --save ../../docs/validation-results             # the evaluation behind the claims (about 14 minutes)
python run_eval.py --seeds 3 --seed-start 9001 --tag pilot --save /tmp         # pilot on the DEV seeds (never quoted)
python run_eval.py --reanalyse <record.json>                                   # recompute the analysis, no model calls
python run_eval.py --regrade <record.json>                                     # re-grade the stored answers with the current grader, no model calls
python make_table.py                                                           # the tables below, generated from the record
python ../../scripts/seed_sign_test.py                                         # includes the module 09 rows
```

Or open `09_graph_instead_of_guessing.ipynb` (executed against `gpt-4o-mini`, outputs kept). Its live cells are single exploratory runs on a development seed; at temperature 0 the same question can still give a different vector answer between runs.

## What the measurements show

Record: [`docs/validation-results/module09_graph-instead-of-guessing_gpt-4o-mini_eval_20261214T183539Z.json`](../../docs/validation-results/module09_graph-instead-of-guessing_gpt-4o-mini_eval_20261214T183539Z.json) (`run_eval.py`, complete, 288 rows, no errors). `gpt-4o-mini` via openai, temperature 0.0, strands-agents 1.69.0, relate-db 1.6.0, 2026-12-14. **12 seeds (1 to 12) x 6 questions = 72 trials per variant, identical across the four variants** (paired). The independent unit is the seed (cluster bootstrap by seed). Tuning (tool descriptions, system prompt, question wording, the call cap) used only the development seeds 9001 to 9003; seeds 1 to 12 were not used for any change. Intervals on rates are 95% Wilson; tokens are provider-reported (MEASURED) for the whole question, tool calls included.

| Variant | Correct, k/n (95% Wilson) | Median tokens (IQR) | Min to max | Errors |
|---|---|--:|--:|--:|
| vector top-5 (`vector`) | 42/72 (47% to 69%) | 1,016 (933 to 2,011) | 873 to 15,001 | 0 |
| vector top-20 (`vector_k20`) | 44/72 (50% to 72%) | 2,268 (2,210 to 4,172) | 2,126 to 49,895 | 0 |
| graph tool (`graph`) | 72/72 (95% to 100%) | 720 (712 to 730) | 702 to 919 | 0 |
| model-written Cypher (`graph_cypher`) | 54/72 (64% to 84%) | 838 (778 to 875) | 751 to 5,176 | 0 |

Comparisons (paired on the same 72 questions; "seed-level sign test" is the net right trials per seed, harness better / baseline better / tie, see rule 8 of the [standard](../../docs/evaluation-standard.md)):

| Harness change | Correctness, k/n (95% Wilson) | Units | McNemar p | Tokens: sum ratio (95% CI) | Verdict | Record |
|---|---|---|--:|---|---|---|
| graph tool (harness-written Cypher templates) vs vector RAG, top-5 chunks | 42/72 (47% to 69%) -> 72/72 (95% to 100%) | 12 seeds | <0.001 | 0.303 (0.225 to 0.436) | more correct (interval above 0; seed-level sign test 12 / 0 / 0, p < 0.001); fewer tokens | [`20261214T183539Z`](../../docs/validation-results/module09_graph-instead-of-guessing_gpt-4o-mini_eval_20261214T183539Z.json) |
| graph tool vs vector RAG with top-20 chunks | 44/72 (50% to 72%) -> 72/72 (95% to 100%) | 12 seeds | <0.001 | 0.197 (0.144 to 0.254) | more correct (interval above 0; seed-level sign test 11 / 0 / 1, p = 0.001); fewer tokens | [`20261214T183539Z`](../../docs/validation-results/module09_graph-instead-of-guessing_gpt-4o-mini_eval_20261214T183539Z.json) |
| vector RAG, top-20 instead of top-5 chunks | 42/72 (47% to 69%) -> 44/72 (50% to 72%) | 12 seeds | 0.77 | 1.54 (1.00 to 2.57) | no detectable change in correctness; more tokens | [`20261214T183539Z`](../../docs/validation-results/module09_graph-instead-of-guessing_gpt-4o-mini_eval_20261214T183539Z.json) |
| model-written read-only Cypher vs the graph tool | 72/72 (95% to 100%) -> 54/72 (64% to 84%) | 12 seeds | <0.001 | 1.32 (1.23 to 1.48) | less correct (interval below 0; seed-level sign test 0 / 12 / 0, p < 0.001); more tokens | [`20261214T183539Z`](../../docs/validation-results/module09_graph-instead-of-guessing_gpt-4o-mini_eval_20261214T183539Z.json) |
| model-written read-only Cypher vs vector RAG, top-5 chunks | 42/72 (47% to 69%) -> 54/72 (64% to 84%) | 12 seeds | 0.029 | 0.4 (0.288 to 0.596) | more correct (interval above 0; seed-level sign test 9 / 1 / 2, p = 0.021); fewer tokens | [`20261214T183539Z`](../../docs/validation-results/module09_graph-instead-of-guessing_gpt-4o-mini_eval_20261214T183539Z.json) |

Per question kind, descriptive only (12 questions per cell, below the standard's 30, so no verdict is drawn from it):

| Question kind | vector top-5 | vector top-20 | graph tool | model-written Cypher |
|---|--:|--:|--:|--:|
| `lookup` | 11/12 | 12/12 | 12/12 | 12/12 |
| `count_filter` | 4/12 | 2/12 | 12/12 | 3/12 |
| `cheapest` | 7/12 | 9/12 | 12/12 | 12/12 |
| `avg_rate` | 2/12 | 3/12 | 12/12 | 12/12 |
| `none_match` | 12/12 | 12/12 | 12/12 | 12/12 |
| `cities_without` | 6/12 | 6/12 | 12/12 | 3/12 |

How to read it:

- **The graph tool was right in every trial and the vector tool was not.** 72/72 against 42/72 on the same questions, with about 0.30 of the tokens (per call the graph tool returns about 5 to 50 tokens and five chunks about 400, ESTIMATES from `count_tokens`; the measured totals are in the table). The gap is in the kinds that need aggregation: count 12/12 against 4/12, average 12/12 against 2/12, cheapest 12/12 against 7/12.
- **More chunks did not fix it.** Top-20 instead of top-5 was 44/72 against 42/72 (no detectable change in correctness) at 1.5 times the tokens. The graph tool against top-20 is more correct with fewer tokens (ratio 0.197). The record also stores, per vector trial, whether every hotel the answer depends on was ever retrieved: with top-5 that happened in 11 of 72 trials (right in 11 of 11; right in 31 of the other 61), with top-20 in 20 of 72 (right in 16 of 20; 28 of the other 52). The right answers on incomplete retrieval are mostly the NONE answers described in the caveats.
- **Letting the model write the Cypher gave back most of the gain.** Model-written read-only Cypher was more correct than top-5 vector RAG (54/72 against 42/72, p = 0.029, seed-level 9 / 1 / 2) but less correct than the harness templates (54/72 against 72/72) and used 1.32 times the tokens (interval 1.23 to 1.48). It was right on `cheapest`, `avg_rate` and `lookup` (36/36) and wrong on `count_filter` (3/12) and `cities_without` (3/12).
- **The lookup control behaved as expected.** A single named fact was found by every variant (11/12 to 12/12): vector search is not weak at finding one document, it is weak at covering a set.

## Caveats

- **What "honest empty" did and did not show.** All four variants were right on `none_match` (12/12). The vector variants answered NONE on every `cities_without` question (12/12 times), so they were right only on the 6 even seeds where the true answer is NONE and wrong on the 6 odd seeds. The system prompt tells every variant to say NONE when the tools show no match, so NONE was the vector agent's default, and the record cannot separate "the agent knew" from "the agent defaulted". The failure of vector RAG here is about sets and numbers, not about inventing a hotel.
- **A wrong empty is not an honest empty.** The record does not store the Cypher the model wrote, so it does not say why model-written Cypher missed 9 of 12 `count_filter` and 9 of 12 `cities_without` questions. In two single dev-seed runs I inspected, a `cities_without` query first failed with an undefined variable and was retried as `NOT EXISTS ((:Hotel)-[:LOCATED_IN]->(c) AND (:Hotel)-[:OFFERS]->(:Amenity {...}))`: the two anonymous hotels are not the same hotel, the query parsed, returned no rows, and the model reported NONE. A `count_filter` query used a variable named `Hotel` without a label and needed a second try. The read-only guard stops writes, not wrong reads.
- **The templates were written with the question kinds in mind.** The `aggregate` values mirror the six kinds, so 72/72 shows that a harness-written template works when one exists, not that a graph tool answers any question. A question outside the templates (the exercise) needs a new template, and that is the cost of the headline variant. The vector variants had no equivalent advantage: the same question text goes to the model in all variants.
- **Questions need aggregation by design.** Count, cheapest and average questions are drawn so that 2 to 5 hotels of a 6 to 9 hotel city match. The `lookup` control shows the opposite case. A real FAQ workload with mostly single-document questions would show a smaller gap.
- **A weak embedder.** The baseline uses the offline `HashingEmbedder` (character n-grams), not a trained embedding model. A better embedder retrieves the right hotels more often; whether it closes the gap was not measured. The claim is limited to this baseline and to top-k retrieval that cannot cover a set of 6 to 9 hotels with 5 chunks.
- **One vendor, one model, temperature 0, synthetic data.** `gpt-4o-mini`, seeded hotels and 12 seeds. Per-kind cells are 12 questions.
- **The grader changed after the run, once.** The first `cities_without` grader only recognised the cities of the seed, so a made-up city would have passed. It now counts any of the 12 known cities. `run_eval.py --regrade` re-graded the stored answers with the final grader: 0 of 288 rows changed, and the record says so (`regrade`).
- **Tool-call cap.** 7 of 288 trials hit the 6-call cap (5 `vector`, 1 `vector_k20`, 1 `graph_cypher`). Before the cap existed, a `vector_k20` pilot trial on dev seed 9002 kept searching until Strands reported a context window overflow and never returned. The cap is part of the harness for every variant.
- **Git state.** The record stores the commit SHA and `git_dirty: true`: the module was uncommitted work when it ran. Wall time is not stored in the record (the file timestamps give about 14 minutes sequential).

### Relate API notes (relate-db 1.6.0, checked against the installed package)

- `relate.connect(path, read_only=False)` returns a DB-API connection. `db.execute(cypher, params)` returns a `Cursor`; `fetchall()` gives `Record` objects (dict subclass). Parameters use `$name`.
- **Connections are thread-affine.** Using a connection from another thread raises `ProgrammingError`. Strands runs synchronous tools on worker threads, so a store opened on the main thread failed on the first tool call. `HotelStore` runs every database call on one dedicated thread (`ThreadPoolExecutor(max_workers=1)`) and callers wait for the result.
- **`read_only=True` needs a file.** An in-memory database is empty when opened read-only, so the store builds a temporary file database, closes it (which persists it), and reopens it read-only. Writes then fail with `OperationalError`.
- `db.classify(cypher)` returns the plan-derived `query_type` (`r`, `w`, `rw`, `s`) without running the statement. `CREATE` and `DELETE` are `w`, `SET ... RETURN` is `rw`. It is the guard for model-written Cypher.
- `vector.similarity.cosine(a, b)` takes two lists of floats and returns (1 + cosine) / 2, so scores are in [0, 1] and the ranking equals a cosine ranking (a test compares it with `token_lab.cosine`). A 512-float list property per `Chunk` node worked; the search here is a scan over 36 to 54 chunks, and no vector index was created or tested.
- The version is young (1.6.0 was tested). Pin it, as `requirements.txt` does.

## Exercise (stretch, 7 minutes)

Add a template `busiest_city(amenity)`: which city has the most hotels with that amenity (ties return every city). Write the Cypher with the amenity as a parameter, compute the same answer in Python from `world.hotels`, and check that they agree on every seed and amenity, with no model. Then ask what the model would have to do to answer the same question from 5 chunks. The solution is [`solutions/09_add_template.py`](../../solutions/09_add_template.py) (covered by `tests/test_m09_graph.py`).

## Token budget

The full evaluation (12 seeds x 6 questions x 4 variants = 288 trials) used 566,152 measured tokens (vector 174,579, vector_k20 268,914, graph 52,907, graph_cypher 69,752). Cost is an estimate from the tokens and your provider's price page; no bill was checked. The last pilot on the dev seeds (72 trials) used about 161,000 more and is not in the record, and earlier pilot runs that were aborted are not counted. The notebook's live cells use about 7,000 tokens.

## Files

| File | What it is |
|---|---|
| `src/token_lab/m09_helpers.py` | seeded generator, questions, Python ground truth, grader (stdlib only) |
| `hotel_graph.py` | `HotelStore`: builds the graph and chunk vectors in Relate, vector search, templates, read-only Cypher |
| `hotel_tools.py` | the four tool sets (Strands tools bound to one seed's store), the system prompt, the call cap |
| `run_eval.py` | the evaluation, `--reanalyse`, `--regrade` |
| `make_table.py` | README tables generated from the record |
| `offline_demo.py` | Part A without a model |
| `09_graph_instead_of_guessing.ipynb` | the same flow cell by cell, executed |
| `../../solutions/09_add_template.py` | exercise solution |
