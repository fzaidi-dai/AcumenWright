# RAG_Wright: an open-source engine for AI products that know your domain

*Turn your documents into knowledge a model can use, get answers you can check, and build agents that work from both.*

By Farhan Zaidi, DreamAI

A language model knows a great deal about the world and nothing about your business. It hasn't read your contracts or your test reports, and it doesn't know what your industry means by "batch" or "breach". Ask it anyway and you may get a confident answer.

RAG_Wright is an open-source Python engine for building AI products that know those things. It has three parts:

- **Knowledge.** It turns your documents into a search index and a knowledge graph, organized by the terms of your field.
- **Answers.** It answers questions from that knowledge and shows the source, or says the documents don't cover it.
- **Agents.** It runs AI agents that plan and carry out work with the tools you give them, ask a person when they need to, and stop at the limits you set.

You bring the documents, the domain and the screens. I call it an engine because it has no user interface and no industry built in.

The name comes from where it started. RAG is retrieval-augmented generation: find the relevant text first, then have a model answer from it. That is now one part of three.

![Your product on top, the engine's three parts in the middle, and what they share underneath](diagram.png)

## Knowledge: documents, a graph and an ontology

The engine reads PDFs, Office files, spreadsheets, and files embedded inside other files. It builds two things from them, in one database.

The **search index** finds text by meaning and by keyword. The **knowledge graph** stores facts as records with links between them: this batch, this test, this supplier. Search finds passages that resemble your question. A graph can follow a connection from one record to the next, even when the two facts are in different documents.

What goes into the graph is decided by an **ontology**, a file that says which things exist in your field, what they're called and how they relate. It can also hold the rules they must follow. You can write one yourself, import one from a database schema, or have the engine draft one from your documents for a person to review.

The ontology keeps the model on your terms:

- The graph accepts only the kinds of record you declared.
- A record can't cite text that isn't in the passage it was read from. The engine refuses it.
- Your rules sit in one file that a domain expert can read, and every record is checked against them on its way in. Say a tensile test must have a strength above zero. A test sheet that says 0 gives a record that stays out of the graph, and the report says which rule it broke. A rule can also be softer and let the record in, marked for a person to check.

A model can still misread a real sentence, and a wrong number that breaks no rule still gets in. But an invented fact has fewer ways in, and a wrong one is easier to trace. If a person corrects it, the correction stays when the document is read again.

## Answers: a source, or no answer

The quickstart example comes with two short quality reports from a textile mill. I asked:

> Which batch failed its tensile test, and what happens to it now?

It answered:

> Batch B-2002 is the batch that did not pass its tensile test: it is held and will not ship, and the supplier will repeat the tensile test on it within ten working days, with the batch released only if the retest reaches 400. The tensile test is measured against a minimum of 400 newtons.

The answer came with three citations, each pointing to a sentence in the summer report. Then I asked for something the reports don't cover, the moisture content of batch B-2002:

> The evidence does not state the moisture content of batch B-2002.

It marked that result as an abstention. Code can test for that, so an app can show "not found in your documents" instead of a paragraph that sounds like an answer.

The rule I care about most is that an answer shows its source or declines. When a wrong answer looks well sourced, nobody checks it, and I'd rather have no answer. The catch is that a system allowed to decline will sometimes decline a question it could have answered. I'll write about how often in a later article.

## Agents: a model with a job, and limits

Some work takes more than one question: compare these reports, find the exceptions, draft the summary. That is a job for an agent, a model that plans steps and uses tools.

The software around that model is called a **harness**. It decides which tools the model has, what happens when a step fails, and when to stop. RAG_Wright's harness splits the work into three roles: one talks with the person, one plans, and workers do the work. You define the workers and their tools, which can include searching your index and reading your graph.

The harness can also:

- pause to ask a person, and carry on when the answer comes, even days later
- limit what a run may spend, and what each customer may spend in a day, week or month
- let a cheap model try first, and move up to a stronger one if a check fails
- record each run, so you can see what happened and turn a failure into a test

The same agent can serve your own app, or Claude and ChatGPT through MCP (Model Context Protocol), the standard those apps use to reach outside tools.

## What you write

For the question-and-answer example, two things. The first is a **pack**, the ontology file. This one declares a single record type, a section of a report:

```turtle
qa:ReportSectionNode a eng:KgVertexType ; eng:vertexName "ReportSection" ;
    eng:kgProperty "section_id:STRING", "title:STRING", "span_id:STRING", "confidence:STRING" ;
    eng:uniqueIndexOn "section_id" .
```

The second is an **extractor**, one Python function that receives a piece of a document and returns the records it finds:

```python
async def extract(unit, *, source_doc_id):
    title = unit.text.strip().splitlines()[0].lstrip("#").strip()[:200]
    return UnitExtraction(nodes=[KgNode("ReportSection", "section_id", {
        "section_id": f"{source_doc_id}:{unit.index}", "title": title,
        "span_id": unit.anchor.span_id, "confidence": "EXTRACTED"})])
```

This one only takes each section's heading. A real one uses rules, a trained classifier or a language model to pull out the facts you care about. The `span_id` is the citation: it names the exact stretch of text a record came from.

Ingesting both reports and answering the first question took one paid model call and cost $0.002, because this extractor is plain Python and the search vectors are computed on your own machine. An extractor that calls a language model adds to that. For an agent, you also define its workers, tools and prompts.

## Why no industry is built in

The engine started with contracts, and the legal vocabulary lived inside it. That worked, but an engine with one industry built in isn't general, so we moved all of it out. Today a contracts product and a textiles product run on the same engine, each with its own vocabulary in its own pack.

## When to use it, and when not to

Use it to build a product where the documents have structure that matters, such as contracts, inspection reports, specifications or policies, and where someone will act on the result and needs to check it.

If you only want to chat with a handful of PDFs, upload them to an assistant instead. RAG_Wright isn't a finished application: you need to be comfortable in Python and willing to run a database.

It's also young. The first release was in October 2026 and the project is still marked alpha, so expect the interface to change between versions. Large releases come with a migration guide.

## Try it

You need Python 3.12, Docker for the database, and an OpenRouter key or your own model server. The [quickstart](https://github.com/fzaidi-dai/RAG_Wright/blob/main/docs/quickstart.md) runs the textile example from start to finish, and the [installation page](https://github.com/fzaidi-dai/RAG_Wright/blob/main/docs/installation.md) covers the setup.

Once it runs, replace the two reports with two of your own and ask it something they don't answer.

---

*Farhan Zaidi builds RAG_Wright at DreamAI.*
