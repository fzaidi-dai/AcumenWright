# Topic roadmap: articles and explainer videos

2026-12-26, agreed. It turns `achievements.md` into topics, grouped into ten series, with a suggested order.
Titles are working titles.

**How to read the tables**

- **Draws on**: the item numbers in `achievements.md`, where each fact and its source are.
- **Form**: article, video, or both. A topic is a video only when there is something to watch.
- **Needs**: what is missing before we can write or film. "Nothing" means the material exists; every demo is still run
  again before filming, and every figure is given with its sample size.

**Who we write for**

| Reader | What they want to know | Series |
|---|---|---|
| **Engineers building with LLMs** | how to do it, and what goes wrong | B, C, D, F, G, H |
| **Technical leads and architects** | which design to choose, and why | A, C, E, F, I |
| **Developers who work with coding agents** | how to get reliable work from one | J |
| **Founders and product people** | what can be built and sold on this | A1, G2, G5, J4 |

---

## The first eight

These come first because each stands alone, needs little new work (a diagram for A1, a fresh run for D1), and shows a
different side of the engine.
Two explain what it is; six are lessons that interest people who have never heard of it.

| Order | Topic | Form | Why here |
|---|---|---|---|
| 1 | **A1** What RAG_Wright is, and what it is for | both | everything later links back to it |
| 2 | **D1** Stop asking the provider for JSON | article | a problem most LLM developers meet; clear numbers |
| 3 | **A2** From two documents to a cited answer on your laptop | video | the reader can try it the same day |
| 4 | **F1** The agent that talks should hold no tools | both | our strongest opinion on agents, with a measured failure |
| 5 | **B1** Our slow OCR was not OCR | article | a debugging story, easy to follow |
| 6 | **C1** Why "say you don't know" does not work | article | a surprising result, and we show the price of the fix |
| 7 | **F3** A cheap model's second try, and the judge that was wrong | both | new in 0.26.0, with a demo |
| 8 | **J1** How we build with a coding agent | article | reaches the widest audience |

After these, I suggest alternating: one topic that teaches the engine, then one lesson.

---

## Series A. What it is, and why it is built this way

| # | Topic | What it says | Draws on | Form | Needs |
|---|---|---|---|---|---|
| A1 | What RAG_Wright is, and what it is for | Documents become a knowledge graph; answers and agents work from it, with citations. What you write, and what the engine does | 1.1 to 1.3, 1.6, 1.7 | both | one clear diagram |
| A2 | From two documents to a cited answer on your laptop | Install, ingest, ask, and follow a citation back to its sentence | 11.1, 3.1, 1.7 | video | nothing (`quickstart.py`) |
| A3 | One engine, two unrelated industries | Contracts and textiles run on the same code. We took our own first domain out to make that true, and found 13 places in the agent code where we had expected 3 | 1.1, 17.1, 15.11 | article | nothing; say "a contracts product" and "a textiles product" |
| A4 | Put knowledge in the ontology and behaviour in code | Why vocabulary and rules live in one file, and what to do when generated files go stale | 1.5, 14.6 | article | nothing |
| A5 | One database for search and graph | What we avoid by not running two stores, and what we give up | 1.4, 3.3, 5.1 | article | an honest section on the drawbacks |
| A6 | Architecture rules that fail the build | Tests that stop forbidden imports, domain words in the engine, and docs naming things that do not exist | 1.8 | article | nothing |

## Series B. From documents to a knowledge graph

| # | Topic | What it says | Draws on | Form | Needs |
|---|---|---|---|---|---|
| B1 | Our slow OCR was not OCR | Four minutes a contract came from a check that distrusted one correct page | 14.1, 2.2 | article | nothing |
| B2 | When you really need a vision model to read a page | OCR engines hardly differ on readable scans, and all fail on a very bad one. Choose page by page, and report what nobody could read | 14.2, 2.4, 2.2 | article | a sample page we may show |
| B3 | Build a knowledge graph from your own documents | You write one function, the extractor. The engine handles parsing, resuming, reruns and bad files. Try your settings before paying for a model | 3.1, 3.2, 3.5, 3.6, 2.5, 2.6 | both | a public document set richer than the quickstart's |
| B4 | Tables, spreadsheets and files inside files | What usually breaks, and how a row becomes a record with its source | 2.1, 2.3 | both | a public spreadsheet with embedded files |
| B5 | "Acme Ltd" and "ACME Limited": when to link names, and when not to | Matching against a list you control, and leaving unknown names unlinked | 3.4 | article | nothing |
| B6 | Let a model draft your ontology, not decide it | It proposes terms with quotes, and a person decides. It found about half of what we had hidden, below our own target | 4.1, 14.7 | both | nothing (`ontology_derivation.py`) |
| B7 | An ontology that grows with use | Start from a database or an OKF bundle, then add terms when a document or a question uses a new word | 4.2 to 4.4 | both | a short demo of the review loop |
| B8 | What the knowledge graph adds | Questions that search over text answers badly | 5.2, 3.3, 1.6 | both | **your feedback on the comparison; not planned before then** |

## Series C. Answers you can trust

| # | Topic | What it says | Draws on | Form | Needs |
|---|---|---|---|---|---|
| C1 | Why "say you don't know" does not work | Asked about missing clauses, 20 of 20 answers looked real. Making the model state its support every time fixed that, and made it decline 4 of 20 it could have answered | 14.5, 5.4, 1.7 | article | nothing |
| C2 | What happens between a question and its answer | Two kinds of search, a graph query, a verdict on each passage, and reading many passages at once | 5.1 to 5.3, 5.5 | both | an animation or step-by-step trace |
| C3 | Never let a classifier decide what can be found | Unlabelled clauses vanished from answers. Use labels to rank, never to hide, and keep our own labels out of the evidence | 14.3, 14.4 | article | nothing |

## Series D. Working with models

| # | Topic | What it says | Draws on | Form | Needs |
|---|---|---|---|---|---|
| D1 | Stop asking the provider for JSON | The same call: about 60 s with a JSON schema, 1.5 s as plain text with simple tags | 13.1, 7.2 | article | a fresh run, since providers change |
| D2 | Your 60-second timeout can take ten minutes | Each byte received restarts the clock. What a real deadline looks like | 13.2 | article | a small script that shows it |
| D3 | Change models without changing code | A profile holds what is odd about each model. Why we changed our default several times, and why you should pin a dated one | 7.1, 7.5, 7.6, 17.5, 13.4, 13.8 | both | nothing |
| D4 | Many LLM calls are really decisions | Rule, classifier, decision model or LLM: how to choose. One contract fell from $0.277 to $0.013 | 7.3, 7.4, 13.5 to 13.7, 6.3 | both | nothing |
| D5 | Turn reasoning on for each step, not for the whole system | The same tool chosen in 4.3 s and in 34.8 s | 13.3 | article | more than the one question we measured |
| D6 | Run a 27B model on one GPU | Fitting 52 requests at once, starting faster from a snapshot, and closing the door the usual recipe leaves open | 11.3, 16.1 to 16.3 | both | approval for GPU time to film (`model_server.py`) |

## Series E. Capabilities, and discovery with ARD

| # | Topic | What it says | Draws on | Form | Needs |
|---|---|---|---|---|---|
| E1 | Register once, call by name | Functions, models, graphs, skills, MCP tools and agents share one catalogue. Build one of each | 6.1, 6.3, 6.4 | both | a short demo script |
| E2 | What ARD is, and why we support it | How one agent finds another's capability by describing a task | 6.2 | article | a fresh reading of the ARD standard |
| E3 | An agent as a building block | Calling an agent by name inside another, with limits passed down and questions passed up | 8.9 | article | nothing (`agent_quickstart.py`) |

## Series F. The agent harness

| # | Topic | What it says | Draws on | Form | Needs |
|---|---|---|---|---|---|
| F1 | The agent that talks should hold no tools | With one tool left it delegated 0 of 10 questions, and a warning written in four places was ignored. So we split talking, planning and working | 8.1, 8.2, 15.1, 15.2, 17.4 | both | nothing (`harness_quickstart.py`) |
| F2 | Four ways a worker can act | Calling tools one at a time, or writing programs: `react`, `ptc`, `codeact` and `rlm`. When each is right, and where the code runs | 8.6, 8.7, 15.9 | both | one task run in all four; `agent_quickstart.py` shows only `codeact` |
| F3 | A cheap model's second try, and the judge that was wrong | Trying again, moving up to a stronger model, voting and picking the best. A second try fixed 5 of 7 mistakes, but 7 of the 16 answers the judge rejected were right | 8.8, 15.6 to 15.8 | both | nothing (`worker_patterns.py`) |
| F4 | Your agents spend their tokens carrying files | 63% of one run's input was the same four files. Pass a reference instead | 8.5, 15.4 | article | a before-and-after trace |
| F5 | Let a decision model route, and check what it silences | Our router was fast, and stopped the agent asking on 22 of 22 unclear questions. How we found and fixed it | 8.3, 15.3 | article | nothing |
| F6 | An agent that waits days for your answer | Stopping, asking, and continuing in another process with its files. Often a "lost" answer was already saved | 8.4, 15.10 | both | a short demo |
| F7 | Count the money before the call | Why parallel calls pass a limit checked afterwards. Limits for each run, day and tenant | 8.10, 8.11, 15.5 | article | nothing |
| F8 | Name a failure by who can fix it | Retry, tell the model, ask the person, or stop | 8.12 | article | nothing |

## Series G. MCP and MCP Apps

| # | Topic | What it says | Draws on | Form | Needs |
|---|---|---|---|---|---|
| G1 | Put your agent inside Claude or ChatGPT | Serving it over MCP: long runs, questions back to the person, and sign-in | 9.1, 9.3, 9.4 | both | a public HTTPS address to film with; one full session in ChatGPT, which we have not run yet (needs the user's account) |
| G2 | Give an MCP tool a screen | Tables and pages inside the chat, and when plain text is better | 9.5 | both | a browser host (`mcp_app.py`) |
| G3 | The same screens in your own chat | One view, shown in Claude and in your product | 9.6 | video | nothing (`chat_with_views.py`) |
| G4 | Never let the model choose the tenant | A model fills in tool arguments, so the customer must never be one | 9.2, 11.4 | article | nothing |
| G5 | Sell your agent by the call | Prepaid credits, a hold before each call, and Stripe | 9.7 | both | a Stripe test account (`paid_desk.py`) |

## Series H. Seeing what happened, and testing it

| # | Topic | What it says | Draws on | Form | Needs |
|---|---|---|---|---|---|
| H1 | A live view and a lasting record are two different things | Langfuse to watch a run now, ATIF to keep it. Keeping secrets out of both, and tenants apart | 10.1 to 10.3 | both | a clean trace to show |
| H2 | Turn a failed run into a test | Judge, collect, review, run again, compare. A model's own answer is never used as the right one | 10.5, 8.13 | both | a short demo |
| H3 | Evals from an expert's spreadsheet | What to measure for each kind of capability, and why an error is not a wrong answer | 10.4 | article | nothing |
| H4 | Your measurements can lie | Tests that could not fail, benchmark runs that passed by doing nothing, and why 36 runs cannot rank models | 16.6 to 16.8 | article | nothing |

## Series I. Running it

| # | Topic | What it says | Draws on | Form | Needs |
|---|---|---|---|---|---|
| I1 | From your laptop to Modal | The same product on one machine and then deployed: model server, web app and job. The mistakes that cost us most | 11.1, 11.2, 11.4 | both | a small product to deploy; approval for the cost |
| I2 | Three production problems that were not where we looked | A PDF library that crashes Python, a GPU layer that needed a lock, and an 80-second first search | 16.4, 16.5 | article | nothing |

## Series J. Building with coding agents

| # | Topic | What it says | Draws on | Form | Needs |
|---|---|---|---|---|---|
| J1 | How we build with a coding agent | One task, a failing test, a live test, two reviews, a person's approval, one commit. About 1,250 commits in six months | 12.5, 11.5 | article | nothing |
| J2 | No library call from memory | The agent looks up each call in a graph of the installed source first | 12.4 | both | nothing |
| J3 | Ship your skills inside your package | Instructions for coding agents that always match the installed version | 12.1 | article | nothing |
| J4 | From an idea to a product, with an agent | The path from spec to back end, screens and deployment, using the skills | 12.2, 12.3 | video series | **a demo product to build on camera**; the largest item here |
| J5 | What we removed, and why | A domain, a compiler, a retrieval method, and tools we took from the agent | 17.1 to 17.5 | article | nothing |

---

## Suggested order after the first eight

Each group can be finished before the next begins.

1. **Build your first one:** B3, D3, E1, B6, F2. After these a reader can build a small product.
2. **Lessons on agents and cost:** D4, F4, F5, F7, D2, H4. Each needs little or no new work.
3. **Put it in front of people:** G1, G2, G3, G4, F6, G5.
4. **Run and measure it:** I1, D6, H1, H2, H3, C2.
5. **Design opinions:** A3, A4, A5, A6, C3, F8, J2, J3, J5.
6. **The rest, as time allows:** B2, B4, B5, B7, D5, E2, E3, I2.

B8 goes in wherever you decide, once we have agreed how to compare. J4 is its own project, best started after group 3.

## Demos we would have to make

| Demo | For |
|---|---|
| A larger public document set, with tables | B3, B4, C2, and probably B8 |
| One task done by all four kinds of worker | F2 |
| One capability of each kind, registered and called | E1 |
| A run that stops, asks, and continues in a new process | F6 |
| A failed run turned into a test | H2 |
| The ontology review loop | B7 |

The document set is worth making first, because several topics share it.

## Decided (2026-12-26)

1. **The topics and their order** are agreed as above.
2. **TexWright and RuleWright are not named** in anything we publish, for now. Write "a product built on the engine", or
   name only the industry. This may change later.
3. **Medium is where we publish.** Some articles also get a shorter or adapted version for LinkedIn or X, written for
   that place and linking to the full article.
4. **Articles carry the name Farhan Zaidi, DreamAI**, in the first person. Each gets a humanizing pass as its last step.
5. **How we describe the engine** is in `positioning.md`, the master document: knowledge, answers, agents, connection and improvement.
6. **The engine will be named AcumenWright** (chosen 2026-12-27), before the first article is published. The drafts say RAG_Wright until then.

## Still open

1. **How to show what the graph adds (B8)**: to be agreed when we reach it.
2. **Where the videos are hosted.**
