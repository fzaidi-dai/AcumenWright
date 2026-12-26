# How we describe the engine

2026-12-26, agreed. The wording every article, video and front page starts from. It comes from the topic roadmap, the
achievements list and the core docs, and each claim was checked against the code as of 0.26.0. The rule claims were
updated on 2026-12-27, when the engine began enforcing the ontology's rules; they are true of the release after 0.26.0.

## The idea underneath

A language model does not know your business. The engine gives it three things: **your knowledge** in a form it can use,
**a way to answer that can be checked**, and **agents that do work with it, inside limits you set**. The ten series in
`topics.md` each explain part of that.

## The description, at four lengths

**One line**
> An open-source engine for building AI products and agents that work from your own documents and your domain's rules.

**Three sentences, for anyone**
> RAG_Wright is an open-source engine for building AI products on an organization's own knowledge. It reads your
> documents, connects the facts in them using your field's own terms, and answers questions with the source shown. On top
> of that you can build AI agents that plan and carry out work, ask a person when they need to, and stay within a budget.

**For engineers**
> RAG_Wright is a Python engine with three parts. The first turns documents into a hybrid search index and a knowledge
> graph, shaped by an ontology you write, import or have drafted for you. The second answers from them with citations, or
> declines. The third is an agent harness: a planner and workers around any LLM, with questions to people, spend limits,
> tracing and evals. You bring the domain and the screens.

**For architects**
> The engine holds mechanism and no domain. Domain knowledge lives in an ontology pack, models sit behind profiles, and
> search and graph share one database. Capabilities and agents are registered by name and can be served over MCP. A
> product depends on the engine and never the reverse, so unrelated industries run on the same code.

## The parts

| Part | What it does | Series |
|---|---|---|
| **Knowledge** | documents to a search index and a knowledge graph, shaped by an ontology | A, B |
| **Answers** | hybrid search, graph reads, citations, declining | C |
| **Agents** | the harness: talking, planning, working, asking people, trying again | F |
| **What they share** | models, capabilities, MCP, spend limits, tracing, evals, deployment | D, E, G, H, I |

Series J is about how we build it, not what it is.

## What we may say about the ontology

| Say | Because |
|---|---|
| You can write an ontology, import one from a SQL schema, a live PostgreSQL database or an OKF bundle, or have one drafted from your documents for a person to review | ADR-0163, `ontology-derivation.md` |
| The graph holds only the types your ontology declares | a write to an undeclared type fails |
| Records cannot cite text that is not there | `check_extraction` refuses a source that is not in the passage being read, and a set of records with no source at all |
| The engine enforces your ontology's rules on what goes into the graph: a record that breaks one stays out, is marked for a person, or is only reported, as the rule says | ADR-0170; `examples/ontology_rules.py` shows it |
| What a person corrected or rejected stays that way when the document is read again | ADR-0171; the product records it with `correct_record` or `reject_record` |
| When a document changes, what it no longer says leaves the graph | ADR-0171; with the engine's own writer, or when a product with its own turns it on |

| Do not say | Because |
|---|---|
| It removes hallucinations | it reduces them and makes them easier to catch; a model can still misread a real source |
| The engine checks answers against your ontology's rules | it checks records as they go into the graph; checking an answer is the product's code |
| The rules catch every wrong value | a wrong value that still meets the rules goes in |
| Every record is guaranteed a citation | the check is on each passage's records together, so a shared value may carry none |

## The name

"RAG" now names one part of three. A new name should cover knowledge and agents, and keep "Wright" (a maker), which our
other names share. On 2026-12-26:

| Name | PyPI | npm | Note |
|---|---|---|---|
| **KnowWright** | free | free | knowledge first, and it sounds like "know right"; no product found in a web search |
| FactWright | free | free | clear about checked answers, says nothing about agents; no product found in a web search |
| OntoWright | free | free | accurate, but only for people who know the word "ontology" |
| DomainWright | free | taken | sounds like web domains |
| GroundWright, AgentWright | taken | free, taken | AgentWright is another agent library |

This is not a trademark check, and web addresses were not checked.

**Decided:** KnowWright (capital W; `knowwright` for the package and the import), changed before the first article is published, because links and search results collect under
the first name people see. The change can come in two steps: the public name first (docs, GitHub, articles), and the
package and `import rag_wright` later, with the old import kept working for a while. Products on the engine import the old
name today.
