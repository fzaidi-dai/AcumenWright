# AcumenWright

**An open-source engine for building AI-native products that know your field.**

![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)
![status: alpha](https://img.shields.io/badge/status-alpha-orange.svg)

AcumenWright turns what your field knows, its rules and its ways of working into agents that do the work, grounded
in your own sources, in your own product or inside AI apps such as Claude. It is efficient by design: each step uses
the cheapest thing that does it well. And it is built to get better as it learns your field.

It is a Python engine. It holds mechanism and no domain: your field's terms and rules live in an ontology pack (a
`.ttl` file that says what exists in your field, what it is called and which rules it must follow), not in code. A
product is a separate repository that depends on the engine, never the reverse, so unrelated industries run on the
same code. You bring the domain and the screens.

AcumenWright was called RAG_Wright up to version 0.27.0. `import rag_wright` keeps working until 1.0, with a
deprecation warning.

## The five parts

- **Knowledge.** Your documents become a hybrid search index and a knowledge graph, in the terms of your field, in
  one database (ArcadeDB). It reads PDFs, Office files, spreadsheets and files inside files. You write one function,
  the extractor, and `build_ingestion(extractor)` runs the rest; records are checked against your rules on their
  way in. Write the ontology, import it from a database, or have it drafted from your documents for a person to
  review.
- **Answers.** Questions are answered with the source shown, or declined when the sources do not say; the code can
  tell which.
- **Agents.** An agent harness is the software around the model: it decides which tools the model has, what happens
  when a step fails, and when to stop. This one runs a planner and workers on any LLM. They call your tools or write
  code that runs in a sandbox, stop to ask a person, and stay within a budget.
- **Connection.** Register a capability or a whole agent once and it can be called by name, found through ARD
  (Agentic Resource Discovery, an open standard for describing what an agent or tool can do) and served over MCP
  (Model Context Protocol, the open standard AI apps use to call tools), with interactive views through MCP Apps
  (its extension for showing a result as an interactive page inside the conversation).
- **Improvement.** A person's corrections are kept when a document is read again, new terms are flagged for review,
  and a failed run becomes a test case. A person decides at each step: the engine does not retrain itself.

Underneath all five: models behind profiles (OpenRouter by default, or your own server), tenants kept apart, spend
limits, tracing and evals.

## For engineers

- **Three public tiers.** `acumenwright.api` (a product's seam), `acumenwright.pack_sdk` (a pack's code) and
  `acumenwright.harness` (a product's agent). Signatures are in the generated [API reference](docs/api/).
- **A capability catalog that starts empty.** You register your own capabilities and, if you want them, the
  engine's; each is invoked by name through one API and found by task (`discover`).
- **A rule, a classifier, a decision model, a small LLM or a large one** for each step, chosen by role through a
  model profile.
- **Skills for coding agents ship inside the package** and match its version, with a path from an idea to a
  deployed product.

## Install

```sh
uv add acumenwright
```

You also need an ArcadeDB instance and a model provider. See [Installation](docs/installation.md).

## Quickstart

The runnable walkthrough (a pack, an extractor, two documents, a question) is
[`docs/quickstart.md`](docs/quickstart.md), with source in [`examples/quickstart.py`](examples/quickstart.py).

## Documentation

- Start: [Concepts](docs/concepts.md), then the [Quickstart](docs/quickstart.md).
- Set up: [Installation](docs/installation.md), [Configuration](docs/configuration.md),
  [Workspaces](docs/workspaces.md).
- Build a product: the [domain-adaptation guide](docs/domain-adaptation/) (a coding agent drives it with the
  `using-acumenwright` skill), [Evals](docs/evals.md), [Observability](docs/observability.md),
  [the agent harness](docs/harness.md).
- Go deep: [Architecture](docs/architecture.md), the [API reference](docs/api/), the
  [ADR (Architecture Decision Record) index](docs/adr/README.md).
- Releases: [CHANGELOG](CHANGELOG.md), [how releases work](docs/releasing.md).

## Development

```sh
uv sync && uv run pytest && uv run ruff check .
```

Working rules for coding agents are in [`CLAUDE.md`](CLAUDE.md). Licensed under [MIT](LICENSE).
