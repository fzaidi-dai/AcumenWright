# What we have built and learned, as of 0.26.0

2026-12-26. The source list for our articles and explainer videos. It says what exists, what we decided and why, what we
measured, and what did not work. The topics and their order are in `topics.md`, and use the numbers below.

**How to read it.** Each item has a number. **★** marks a strong story: we have our own measurement, a failure we can show,
or a demo that runs. Every figure comes from the source named beside it, and most were measured once on one project, so an
article should say so. Part C lists what to settle before publishing.

**In numbers:** first commit 2026-07-04, first release 0.1.0 on 2026-10-06, 36 releases in all, about 1,250 commits, 169
decision records (41 of them now in the RuleWright reference project), 3,267 tests in the suite that needs no network, 16
skills shipped in the package. MIT licensed, on PyPI as `rag-wright`.

---

# Part A. What we have built

## 1. The idea and the architecture

| # | What | Source |
|---|---|---|
| 1.1 ★ | **An engine that carries no domain.** A new domain is an ontology file, an extractor and capabilities, never a change to the engine. Two very different products use it: contracts and compliance, and textiles | ADR-0052, 0067, 0150 |
| 1.2 | **Engine and product apart, one way only.** Products depend on the engine and never the reverse; the engine is open source and the products need not be | ADR-0052 |
| 1.3 | **Three public tiers**: `rag_wright.api` for a product, `pack_sdk` for its domain code, `harness` for its agent. Everything else may change | ADR-0128, 0139 |
| 1.4 | **One store.** ArcadeDB holds the search index and the knowledge graph, so there is no second database to keep in step | ADR-0007 |
| 1.5 ★ | **Knowledge in the ontology, mechanism in code.** Vocabulary, schema, constraints and synonyms live in one `.ttl`; Python holds only behaviour | ADR-0066 |
| 1.6 | **Neuro-symbolic by default.** The graph grounds and constrains; the model reasons over it, not over a whole document | `docs/concepts.md` |
| 1.7 | **Every claim is cited, or the engine abstains.** Each fact carries its source and a confidence tag | FR-S.4, FR-Q.6, ADR-0137 |
| 1.8 | **Architecture rules that are tests**: import contracts, a check on domain words in engine code, docs that may name only what exists | `tests/arch/` |

## 2. Reading documents

| # | What | Source |
|---|---|---|
| 2.1 | **PDF, Office, spreadsheets and embedded files**, hidden sheets included; attachments become linked child documents | ADR-0124 |
| 2.2 ★ | **Trust the text layer first.** Only pages that need it go to a vision model, one page at a time | ADR-0070, 0073, 0075 |
| 2.3 | **Tables survive**: rows become records, a header repeats when a long table is cut, tables split by blank rows are joined again | ADR-0069, 0136, 0141 |
| 2.4 ★ | **Pages nobody can read are reported**, and text a vision model may have invented is flagged | ADR-0155, 0157 |
| 2.5 | **Chunking that follows the document's structure**, with a model only as fallback. Chunking by RLM (recursive language models) stays available | ADR-0058, 0009 |
| 2.6 | **Parsing in separate worker processes**, since the PDF library cannot be shared between threads | ADR-0138, 0158 |

## 3. Building the knowledge graph

| # | What | Source |
|---|---|---|
| 3.1 ★ | **`build_ingestion`**: the engine owns the pipeline; you write one function, the extractor, and replace other steps only if you need to | ADR-0124 |
| 3.2 | **It is a LangGraph graph**: an interrupted run resumes, and a bad document is set aside without stopping the rest | ADR-0050, `docs/specs/langgraph-ingestion/` |
| 3.3 | **Two graphs in one store**: who and what (entities), and the typed facts read from each unit | `docs/concepts.md` |
| 3.4 | **Entity resolution** against a registry you control; an unknown name stays unlinked and is never guessed | ADR-0004, 0013, 0151 |
| 3.5 | **Running it again is safe and cheap**: content hashes skip unchanged work, and writes do not duplicate | ADR-0092, 0142 |
| 3.6 | **Tune before you spend**: `evaluate_ingestion` scores your settings on sample documents with no model call | ADR-0124 |

## 4. Creating an ontology, and keeping it current

| # | What | Source |
|---|---|---|
| 4.1 ★ | **Ontology derivation**: reads documents and proposes missing classes, properties and values, each with a word-for-word quote. It never edits your ontology | ADR-0163 |
| 4.2 | **From a database**: imports SQL schemas or a live PostgreSQL catalogue without a model, and infers undeclared keys from the data | plan rows OD-9, OD-9b |
| 4.3 | **From an OKF bundle** (Open Knowledge Format) | OD-19 |
| 4.4 ★ | **The review loop**: new terms are flagged during ingestion, or when a user's question uses a word the ontology lacks; a person decides; each decision is a small, checked change | OD-13 to OD-17 |

## 5. Finding and answering

| # | What | Source |
|---|---|---|
| 5.1 | **Hybrid search**: dense and sparse vectors from one model (BGE-M3), combined in the database, then reranked | `docs/architecture.md` |
| 5.2 | **Relational questions answered from the graph**, as well as from text | same |
| 5.3 | **A relevance verdict for each passage**, not a score that has to be interpreted | ADR-0088 |
| 5.4 ★ | **An answer always states how far the evidence supports it**, and "none" counts as abstaining | ADR-0137 |
| 5.5 | **RLM synthesis** over many candidate passages | ADR-0015, 0016, 0019 |

## 6. Capabilities, and discovery with ARD

| # | What | Source |
|---|---|---|
| 6.1 ★ | **One way to register, find and call anything**: `subgraph`, `model`, `function`, `agent_skill`, `mcp_tool` and `agent` | ADR-0003, 0041, 0117, 0161 |
| 6.2 | **ARD (Agentic Resource Discovery) cards** with typed inputs and outputs, so other agents can find a capability by task | ADR-0021, 0118 |
| 6.3 | **Swap what is behind a name**: a trained classifier, a decision model or an LLM, with no change to callers | `classification-and-decision-models.md` |
| 6.4 | **The catalogue starts empty.** A product chooses what it exposes | ADR-0118 |

## 7. Models

| # | What | Source |
|---|---|---|
| 7.1 ★ | **Model profiles**: a model's name carries its provider, limits, price and quirks; no provider setting appears in other code | ADR-0006, 0100 |
| 7.2 ★ | **Typed answers from any model** by asking for simple tags in plain text, not provider-side JSON | ADR-0045, 0080 |
| 7.3 ★ | **Decision models** (Jev, Perplexity's decider, Laya): a yes/no, a choice or a score, with a probability and no text | ADR-0119, 0146, 0147 |
| 7.4 | **When to use a rule, a trained classifier, a decision model or an LLM**, with a skill for each | `docs/domain-adaptation/` |
| 7.5 | **OpenRouter by default, or your own model server**; every default can be changed by role | ADR-0125, 0130, 0165 |
| 7.6 | **Usage and cost returned with the answer**, cached input counted | ADR-0105 |

## 8. The agent harness

| # | What | Source |
|---|---|---|
| 8.1 ★ | **Three tiers**: one talks with the person, one plans, workers do the work. The one that talks holds no tools | ADR-0160 |
| 8.2 | **One declaration, `AgentDefinition`**, holds all a product must say; the engine derives the rest | ADR-0139 |
| 8.3 ★ | **A decision model routes** between tiers and workers, with the LLM below a threshold | ADR-0146 |
| 8.4 | **People in the loop**: a run can stop, ask, and continue days later in another process, keeping its files | PS-91, 92, 117 |
| 8.5 ★ | **Large results passed by reference**, so models do not copy data between them | ADR-0148 |
| 8.6 ★ | **Workers that act by writing code**: `ptc`, `codeact` and `rlm`, beside ordinary `react` | ADR-0161 |
| 8.7 | **Two places to run that code**: QuickJS inside the process, or Python in a Modal or Daytona sandbox | ADR-0161 |
| 8.8 ★ | **Worker patterns**: `Route`, `Cascade`, `Vote`, `BestOf`, with `Same` and `Judge` | ADR-0167 |
| 8.9 | **Agents as capabilities**: called by name, inside one another, with limits passed down and questions passed up | ADR-0161 |
| 8.10 | **Budgets for each run**, with some kept back so there is always enough left to answer | PS-80, 88 |
| 8.11 ★ | **Spend caps by day, week or month**, for the whole deployment and each tenant | ADR-0168 |
| 8.12 | **Failures named by who can fix them**: retry, tell the model, ask a person, or raise | `building-an-agent-harness` skill |
| 8.13 | **Runs graded against your own rules**, by a decision model where it is sure | PS-72, 79, 95 |

## 9. MCP and MCP Apps

| # | What | Source |
|---|---|---|
| 9.1 | **Everything can be served over MCP**: the agent, single operations, and every kind of capability | ADR-0159, 0166 |
| 9.2 ★ | **No tool ever accepts a tenant as an argument**, since a model fills in the arguments. A test enforces it | ADR-0099 |
| 9.3 | **Long runs**: progress, MCP tasks or background runs, and questions asked inside the client | MCP-2, MCP-3 |
| 9.4 | **Sign-in with OAuth 2.1**, for Claude and ChatGPT | MCP-5 |
| 9.5 ★ | **MCP Apps**: interactive views on tools, seen working in claude.ai | ADR-0164 |
| 9.6 ★ | **The same views in your own chat**, with a reference page | ADR-0166, `examples/chat_with_views.py` |
| 9.7 ★ | **Selling tools by the call**: prepaid credits bought with Stripe, charged for each MCP call | ADR-0162, `examples/paid_desk.py` |

## 10. Tracing, records and evals

| # | What | Source |
|---|---|---|
| 10.1 | **Langfuse for the live view**: one trace for each run, real cost, time to first token | ADR-0113, `docs/observability.md` |
| 10.2 ★ | **ATIF v2.0 for the lasting record**, in files or PostgreSQL, with each tenant kept apart | ADR-0169 |
| 10.3 | **No secret reaches a trace or a record** | PS-113, AT-3a |
| 10.4 | **An eval toolkit**: gold sets from an expert's spreadsheet, a scorer for each kind of capability, repeats, errors kept apart from wrong answers | `docs/evals.md` |
| 10.5 ★ | **Failed runs become test cases**: judge, collect, review, rerun, compare. The model's own answer is never used as the right one | `docs/specs/agent-run-evals/` |

## 11. Running it

| # | What | Source |
|---|---|---|
| 11.1 | **On one machine**: ArcadeDB in Docker, `uv add rag-wright`, and a quickstart from documents to a cited answer | `docs/quickstart.md` |
| 11.2 | **On Modal**: recipes for a model server, a web app and a job, with tests that check the deploy scripts | ADR-0149 |
| 11.3 ★ | **Our own 27B model on one A100**, 16K context, starting from a GPU snapshot | ADR-0110, 0132 |
| 11.4 | **Many tenants in one deployment**, each in a workspace | `docs/workspaces.md` |
| 11.5 | **Releases** batched and published automatically, each large one with a migration guide | ADR-0123 |

## 12. Building with coding agents

| # | What | Source |
|---|---|---|
| 12.1 ★ | **16 skills shipped inside the package**, so a product's coding agent reads the version that matches its engine | ADR-0134 |
| 12.2 | **A path from idea to deployed product**: 14 phases, each with its skills, documents and gate | `docs/domain-adaptation/README.md` |
| 12.3 | **Product skills**: writing the spec, the back end, the front end, MCP Apps. The front-end skill has a scaffold; there is no finished UI template yet | shipped skills |
| 12.4 ★ | **No library call from memory.** Agents look up each one in a graph of the installed source code first | ADR-0008 |
| 12.5 ★ | **How we work with an agent**: one task, a failing test, a live test, two reviews, a person's approval, one commit; decisions and progress kept in files | `CLAUDE.md` |

---

# Part B. What we learned

These carry the opinions, and are probably the best articles. Each gives what we believed or saw, then what we found.

## 13. Models and structured output

| # | Lesson | Source |
|---|---|---|
| 13.1 ★ | **Provider-side JSON is not portable.** The same call took about 60 s with a JSON schema and 1.5 s as plain text on one provider, and never ended on another stack | ADR-0045 |
| 13.2 ★ | **A timeout is not a deadline.** With a 60 s timeout, one attempt ran 591 s, because each byte received restarts the clock. This is why the engine became async | ADR-0057 |
| 13.3 ★ | **Reasoning is a choice for each step.** The same tool was chosen in 4.3 s with reasoning off and 34.8 s with it on (one question, one tier) | harness skill |
| 13.4 | **A "latest" model name moves under you.** One product's score fell from 20 to 14 of 26 with its instructions unchanged; pin a dated model where a score matters | migration guide 0.25.0 |
| 13.5 ★ | **Try a decision model before training a classifier.** On one hard question it scored 0.92 with no training; a trained classifier stopped near 0.82 | ADR-0119 |
| 13.6 ★ | **Many LLM calls in ingestion are really decisions.** One contract went from 277 LLM calls ($0.277) to 215 decision calls ($0.013) | `decision-model` skill |
| 13.7 | **If the answer flips between identical calls, the question is unclear.** Rewrite it; voting barely helped | same |
| 13.8 | **Depend on a hosted model only with a fallback.** Our decision model disappeared upstream one day | ADR-0147 |

## 14. Documents, graphs and retrieval

| # | Lesson | Source |
|---|---|---|
| 14.1 ★ | **"Slow OCR" was not OCR.** Four minutes a contract came from a quality check that distrusted a correct signature page and sent the whole file to a vision model | ADR-0070 |
| 14.2 ★ | **Changing the OCR engine was not the answer.** On readable scans every engine was nearly perfect; on a badly degraded one they all failed, and so did image clean-up and a small vision model. Only a large vision model read it (0.99 of the text), 10 to 30 times slower, so it is used only for pages that need it | `docs/eval/ocr_benchmark.md` |
| 14.3 ★ | **Never let a classifier decide what can be found.** Clauses it could not label vanished from answers, though they were indexed | ADR-0059 |
| 14.4 ★ | **Tell the model about uncertainty, but not inside the evidence**, or it repeats your labels to the reader | ADR-0055 |
| 14.5 ★ | **An optional "I don't know" is not used.** Asked about clauses that were absent, 20 of 20 answers looked like real, cited ones. Making the model state its support every time brought that to 0 of 20, at a price: it then declined 4 of 20 questions it could have answered (one run) | ADR-0137 |
| 14.6 | **Do not move the truth into code because a generated file goes stale.** Fix the generation and let CI check it | ADR-0066 |
| 14.7 ★ | **Ontology derivation is a drafting tool.** It found 48% to 58% of the terms we had held out, against our own bar of 75%, and almost never proposed a duplicate | OD-7f result |

## 15. Agents

| # | Lesson | Source |
|---|---|---|
| 15.1 ★ | **Take the tool away; do not ask the model not to use it.** One warning, written in four places, was obeyed in none of four runs | harness skill |
| 15.2 ★ | **An agent that talks and also holds tools stops delegating.** With one search tool left, it delegated 0 of 10 questions | ADR-0160 |
| 15.3 ★ | **A router can stop an agent asking.** It asked back on 0 of 22 unclear questions sent on by the router. Letting the planner take the first step gave 33 of 36 | `docs/harness.md` section 9 |
| 15.4 ★ | **Agents spend most of their tokens carrying data.** In one run 63% of the input was the same four files, passed along again and again | ADR-0148 |
| 15.5 ★ | **Count the money before the call.** Parallel calls all pass a limit that is checked afterwards | ADR-0168 |
| 15.6 ★ | **A second try is almost free.** A cheap model corrected 5 of 7 real mistakes for $0.0007 a try; a strong model corrected 6 for $0.024 | `second-try.md` |
| 15.7 ★ | **The judge was the weak part**: 7 of the 16 answers it rejected were right. Test a judge on known answers first | same |
| 15.8 | **A vote removes slips, not shared mistakes.** Different models are worth more than one model repeated | ADR-0167 |
| 15.9 | **More code modes are not always better.** Program-only took 7 calls; mixing programs and tools took 23 for the same answer | `docs/harness.md` section 13 |
| 15.10 | **Finished work is usually unread, not lost.** After a timeout the answer was often already in the checkpoint | harness skill |
| 15.11 ★ | **"Our harness is generic" was wrong until measured.** We said 3 modules touched the product; it was 13. A small fake product in another domain is the best test | harness skill |

## 16. Running and measuring

| # | Lesson | Source |
|---|---|---|
| 16.1 ★ | **Compressing the model's working memory (KV cache) doubled capacity**: from 13 to 25 requests at once on one GPU, and 52 with compressed weights too | ADR-0110 |
| 16.2 ★ | **The slow part of a cold start is mostly start-up work, not loading the model.** About 480 s at first, 114 to 245 s with everything cached, then 21 to 67 s from a GPU snapshot (13 s once the container is up; one took 112 s) | ADR-0109, 0132 |
| 16.3 ★ | **A published pattern can leave a door open.** The snapshot recipe exposes unprotected admin routes, so we put a gate in front | ADR-0132 |
| 16.4 | **Native libraries crash in ways Python cannot catch**: the PDF library and Apple's GPU layer each needed a single lock | ADR-0138, 0140 |
| 16.5 | **A database upgrade fixed what we could not.** An 80 s first search after each cold start came from an index being rebuilt | ADR-0145 |
| 16.6 ★ | **Instruments lie confidently.** A test or a number that has never been made to fail proves nothing | harness skill |
| 16.7 | **Benchmarks have faults too.** Two runs that did nothing were marked as passed, because of a name that began with a digit | `model-routing/pilot.md` |
| 16.8 | **Small pilots show faults, not winners.** 36 runs for about $2 found five problems, and we refused to rank the models from them | same |

## 17. What we removed or put on hold

Good material for honest articles, since few teams publish it.

| # | What | Why | Source |
|---|---|---|---|
| 17.1 ★ | The legal domain, out of the engine | an engine with one built-in domain is not general | ADR-0150 |
| 17.2 | GraphWright, our orchestration compiler (on hold) | larger than expected; build orchestration by hand first and learn from it | ADR-0052 |
| 17.3 | Finding answers by browsing OKF files, without embeddings | replaced by a better retrieval design | ADR-0022, 0025, 0127 |
| 17.4 | Direct tools for the chat tier | see 15.2 | ADR-0160 |
| 17.5 | Forcing one model as the default | our default changed several times in six months; the profile design kept each change small | ADR-0079, 0100, 0165 |

---

# Part C. Before we publish

1. **Do not name the two products.** 13.4, 15.2, 15.4 and 16.5 were measured in TexWright; 13.5, 13.6, 14.1 to 14.3
   and 14.5 come from the contracts work. Published pieces say "a product built on the engine" (decided 2026-12-26; it may
   change later). Client documents and names are never used.
2. **We have no current comparison of answers with and without the knowledge graph.** An article on what the graph is worth
   needs one, or must stay with examples of questions that only a graph answers. How to compare them is to be agreed when we
   come to that article.
3. **Most figures are small samples**, measured once. Give the sample size each time.
4. **Outside claims need fresh links**: prices, model names, and what other tools do all change.
5. **Demos we have** (run each again before filming): `quickstart.py`, `ontology_derivation.py`, `harness_quickstart.py`, `worker_patterns.py`,
   `agent_quickstart.py` (public steel-plate data), `mcp_app.py`, `chat_with_views.py`, `paid_desk.py` and `model_server.py`,
   all in `examples/`. Most need a model key; the last needs a Modal account and a GPU.
