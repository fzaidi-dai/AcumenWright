# How we describe the engine: the master document

First agreed 2026-12-26. Rewritten 2026-12-27 for the new name, AcumenWright, and a wider position. **Every article, video,
README and front page takes its message from here.** If a piece needs to say something this page does not, change this page
first.

Each claim was checked against the core docs and the decision records on 2026-12-27. What we say about ontology rules and
kept corrections is true of the release after 0.26.0.

This page holds two kinds of statement. The **position** (sections 1 to 3) says what the engine is for. **What it does**
(sections 4 to 9) says what a reader can use now, unless it is marked planned. An article may use both, but never presents a
plan as something that works.

---

## 1. The idea

**AI-native products are designed around AI from the start.** A simple test: take the AI out, and nothing useful is left.

A language model knows a lot about the world and little about your field: its facts, its rules, how its work is done. It
also cannot do anything by itself. The engine closes both gaps. It gives a model:

1. **your knowledge**, in a form it can use;
2. **answers that can be checked**, or a plain "the sources do not say";
3. **the means to act**: agents that plan, use tools, write and run code, and ask a person, inside limits you set;
4. **a way into other software**: your own screens, Claude and other AI apps, and other agents;
5. **a way to get better** from the corrections and failures of real use.

And it does this **efficiently**: each step uses the cheapest thing that does it well.

## 2. The description, at four lengths

**One line**
> AcumenWright is an open-source engine for building AI-native products that know your field.

**Three sentences, for anyone**
> AcumenWright is an open-source engine for building AI-native products. It turns what your field knows, its rules and
> its ways of working into agents that do the work, grounded in your own sources, in your own product or inside AI apps such
> as Claude. It is efficient by design, and it is built to get better as it learns your field.

**For engineers**
> AcumenWright is a Python engine. It turns documents into a hybrid search index and a knowledge graph, shaped by an
> ontology you write, import or have drafted for you, and answers from them with citations or declines. Its agent harness
> runs a planner and workers on any LLM: they call your tools or write code that runs in a sandbox, stop to ask a person, and
> stay within a budget. Register a capability or a whole agent once and it can be called by name, found through ARD, and
> served over MCP, with interactive views through MCP Apps. You bring the domain and the screens.

**For architects**
> The engine holds mechanism and no domain. Domain knowledge lives in an ontology pack, models sit behind profiles, and
> search and graph share one database. Each step can use the cheapest thing that does it well: a rule, a classifier, a
> decision model, a small LLM or a large one. Everything it can do is a registered capability with a typed contract, open to
> other systems through two open standards: ARD to be found, and MCP to be used. A product depends on the engine and never the
> reverse, so unrelated industries run on the same code.

## 3. The message for each reader

| Reader | What they care about | Lead with |
|---|---|---|
| **Founders and product people** | what can be built and sold | agents that know your field, inside your product or inside Claude, sold by the call if you wish |
| **Engineers** | what they no longer have to build | the ingestion pipeline, the agent harness, and MCP with sign-in, all in one package |
| **Architects** | what they are tied to | no domain in the engine, any model, one database, open standards |
| **Experts in a field** | whether it can be trusted | their terms, their rules, a source for every answer, and their corrections kept |
| **Developers who use coding agents** | how fast they can start | skills that ship inside the package and match its version |

## 4. The five parts

| Part | In one sentence | Series |
|---|---|---|
| **Knowledge** | Your documents become a search index and a knowledge graph, in the terms of your field | A, B |
| **Answers** | Questions are answered with the source shown, or declined | C |
| **Agents** | A harness that plans, uses tools, writes and runs code, asks people, and stops at your limits | F |
| **Connection** | Everything you build can be found by other agents (ARD), used by other software (MCP) and shown to people (MCP Apps) | E, G |
| **Improvement** | Corrections are kept, new terms reviewed, and failures turned into tests | B, H |

Underneath all five: models behind profiles, tenants kept apart, spend limits, tracing, evals and deployment (series D, H, I).
Series J is about how we build it, not what it is.

### Knowledge

| What it does | Where |
|---|---|
| Reads PDFs, Office files, spreadsheets and files inside files; reports the pages nobody could read | ADR-0124, 0155 |
| One database holds the search index and the graph | ADR-0007 |
| The ontology says what exists in your field, what it is called and which rules it must follow. Write it, import it from a database, or have it drafted from your documents for a person to review | ADR-0066, 0163 |
| You write one function, the extractor; the engine runs the rest, resumes after a failure, and skips what has not changed | ADR-0124 |
| Records are checked against your rules on their way in | ADR-0170 |

### Answers

| What it does | Where |
|---|---|
| Searches by meaning and by keyword, reranks, and reads connected facts from the graph | `docs/architecture.md` |
| Cites its sources, or abstains; the code can tell which | ADR-0137 |
| Reads across many passages when no single one holds the answer | ADR-0015, 0016 |

### Agents: the harness

A harness is the software around the model: it decides which tools the model has, what happens when a step fails, and when to
stop.

| What it does | Where |
|---|---|
| **Three roles**: one talks with the person, one plans, workers do the work. Open at any of them, so a product with no chat uses the same agent | ADR-0159, 0160 |
| **Workers that write code.** A worker can call its tools one by one, or write a program that loops, filters and combines, and returns only the result. In a third mode the program itself asks a model about the pieces it picks | ADR-0161 |
| **Code runs in isolation.** Short programs run in an interpreter with no files and no network. Python runs in a separate sandbox, on Modal or Daytona, with the libraries, memory and GPU you name. The network is blocked unless you open it, and no secret goes in by default | ADR-0161 |
| **Code reaches only that worker's tools**, and each call counts against the run's budget and is recorded, as any other call is | ADR-0161 |
| **People in the loop.** A run can stop, ask, and continue days later in another process | `docs/harness.md` |
| **More than one attempt, when it pays**: choose a model for each task, move up to a stronger one, take a vote, or keep the best | ADR-0167 |
| **Agents inside agents.** One agent calls another by name; limits pass down, questions pass up | ADR-0161 |
| **Limits**: calls for each question, and money for each day, week or month | ADR-0168 |

### Connection: ARD, MCP and MCP Apps

**ARD** (Agentic Resource Discovery) is an open standard for describing what an agent or tool can do, so that others can find
it. **MCP** (Model Context Protocol) is the open standard AI apps use to call tools. **MCP Apps** is its extension for showing
a tool's result as an interactive page inside the conversation.

| What it does | Where |
|---|---|
| **Register once, call by name.** Graphs, models, functions, skills, MCP tools and agents share one catalogue, each with a description and a contract. What is behind a name can change and its callers do not | ADR-0117, 0118, 0161 |
| **Found by task, through ARD.** Each capability can publish an ARD card, and an agent can search the catalogue by describing what it needs | ADR-0003, 0118 |
| **Used from anywhere, through MCP.** Serve the whole agent, a single operation, or any capability. Long runs report progress, and a question to the person is asked inside the client | ADR-0159, 0166 |
| **It works the other way too**: your workers can use tools from other MCP servers, with the caller's own credentials | ADR-0166 |
| **People act, not only read.** With MCP Apps a result can be a table to filter, a form to fill or your own page. Write a view once, and it shows in AI apps and in your own chat | ADR-0164, 0166 |
| **Sign-in** with OAuth 2.1, through your own identity provider | ADR-0159 |
| **Sell it by the call**: prepaid credits, bought with Stripe | ADR-0162 |

### Improvement

| What it does | Where |
|---|---|
| A person's correction or rejection stays when the document is read again | ADR-0171 |
| Words the ontology lacks are flagged, from documents and from users' questions; a person decides, and the ontology grows | ADR-0163 |
| A failed run becomes a test case, and the results before and after a fix are compared | `docs/evals.md` |
| Every run can leave a full record in an open format (ATIF), for finding faults now and for training later | ADR-0169 |

A person decides at each of these steps: the engine does not retrain itself. We have not yet measured how much a product
improves over time. To do so, ask the same questions before and after several rounds of corrections.

## 5. Efficient by design

Efficiency comes from many choices, not one feature. Where accuracy costs more, the product decides whether to pay for it.

| What it does | What we measured |
|---|---|
| **A model for each role**, set in a profile that carries its price, limits and quirks | |
| **Rules, classifiers and decision models** in place of LLM calls. A decision model gives a yes or no, a choice or a score, and no text. Use a ready-made one through its profile, or an open one such as Laya, tuned for your field, on your own server | one contract: from 277 LLM calls ($0.277) to 215 decision calls ($0.013) |
| **A decision model routes** the work between agents and workers, and the LLM decides when it is unsure | about $0.00002 and under a second for each decision |
| **Cascades**: a cheap model works first, and a stronger one only if the answer fails a check | a second cheap try cost $0.0007, against $0.024 for the strong model; trying again first cost 18% less for each rejected answer (16 answers) |
| **Votes and best-of**: pay for several answers only where accuracy matters | |
| **Programs in place of many calls**: rows stay in the program, and only the result reaches the model | the same question took 7 calls as a program, and 23 when tools and programs were mixed (one question) |
| **Large results passed by reference**, not copied from model to model | in one run without it, 63% of the input was the same four files |
| **Reasoning chosen for each step** | 4.3 s with it off, 34.8 s with it on, for the same choice of tool (one question) |
| **Your own model on one GPU** | from 13 to 52 requests at once, by our choice of settings |
| **Spend caps checked before each call**, for a tenant and for the whole deployment | |

**Planned, and always called planned:** small models customized by knowledge distillation and by changing their
architecture, and weight-space programming.

## 6. Built for real use

| What it does | Where |
|---|---|
| **Tenants kept apart.** Each has its own workspace, and no tool ever takes the tenant as an argument, because a model fills in the arguments | ADR-0099 |
| **Any model**: through OpenRouter by default, or on your own server | ADR-0100, 0130 |
| **Seen as it runs, and kept afterwards**: Langfuse for the live view, a lasting record for later, known secrets taken out of both | ADR-0113, 0169 |
| **Tested against your experts' answers**, with evals that keep errors apart from wrong answers | `docs/evals.md` |
| **From a laptop to the cloud**: one machine to start, with recipes for running on Modal and on Google Cloud | ADR-0149, 0173 |
| **Made for coding agents**: 17 skills ship inside the package, with a path from an idea to a deployed product | ADR-0134, `docs/domain-adaptation/README.md` |

## 7. What we may say, and what we may not

**About the ontology and the graph**

| Say | Because |
|---|---|
| You can write an ontology, import one from a SQL schema, a live PostgreSQL database or an OKF bundle, or have one drafted from your documents for a person to review | ADR-0163, `ontology-derivation.md` |
| The graph holds only the types your ontology declares | a write to an undeclared type fails |
| Records cannot cite text that is not there | `check_extraction` refuses a source that is not in the passage being read, and a set of records with no source at all |
| The engine enforces your ontology's rules on what goes into the graph: a record that breaks one stays out, is marked for a person, or is only reported, as the rule says | ADR-0170; `examples/ontology_rules.py` shows it |
| What a person corrected or rejected stays that way when the document is read again | ADR-0171; the product records it with `correct_record` or `reject_record` |
| When a document changes, what it no longer says leaves the graph | ADR-0171; with the engine's own writer, or when a product with its own turns it on |

**About agents and connection**

| Say | Because |
|---|---|
| Agents can write code and run it in a sandbox | live on Modal and on Daytona, from the same profile |
| It works inside Claude, with interactive views | seen in claude.ai on 2026-12-17: sign-in, both kinds of view, a filter and a follow-up button |
| It is built to connect to ChatGPT too | it follows OpenAI's published requirements, and the first part of its sign-in was tested; **we have not run a whole session in ChatGPT, so do not say we have** |
| An app without MCP Apps still gets the answer, as text | every tool with a view also answers in words |
| Its capabilities can be found through ARD | cards are written to a registry folder you choose; nothing is listed in a public directory yet |

**Do not say**

| Do not say | Because |
|---|---|
| It removes hallucinations | it reduces them and makes them easier to catch; a model can still misread a real source |
| The engine checks answers against your ontology's rules | it checks records as they go into the graph; checking an answer is the product's code |
| The rules catch every wrong value | a wrong value that still meets the rules goes in |
| Every record is guaranteed a citation | the check is on each passage's records together, so a shared value may carry none |
| Everything an agent says is cited | the engine's answers from your documents are; what an agent's own reply must show is for the product to set |
| It learns by itself | people's decisions improve it |
| It is always cheaper | some patterns, such as votes, spend more to be right more often |
| It comes with an app or a user interface | the product brings its screens; the engine gives views, a run view and examples |
| It is an MCP server, a vector database or an agent framework | each is one piece of it |

## 8. Words we use

| Use | For | Not |
|---|---|---|
| engine | what this is | platform, framework |
| your field | the reader's domain, in text for anyone | vertical, domain (fine for engineers) |
| agent harness | the software around the model | agent framework |
| classifier | any classifier, whoever trained it | trained classifier |
| efficient | cost and speed together | cheapest, cost-effective |
| grounded in your sources | answers and agents that work from the user's documents | hallucination-free |
| planned | anything not built | coming soon, with no more said |

Explain ontology, harness, ARD, MCP and MCP Apps the first time each appears in a piece. TexWright and RuleWright are not
named; write "a product built on the engine".

## 9. The name

**AcumenWright**, chosen 2026-12-27. Acumen is sharp judgement in a particular field; a wright is a maker. Where the
maker is named, write "AcumenWright by DreamAI". It is always written with a capital A and a capital W; `acumenwright` is
only for the package, the import and addresses. The checks and the names we turned down are in
`docs/specs/acumenwright-rename/name-check.md`.

The change is made before the first article is published, because links and search results collect under the first name
people see. The old import keeps working for a while.
