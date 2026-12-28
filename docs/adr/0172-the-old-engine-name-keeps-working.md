# ADR-0172: The engine's old name keeps working where something depends on it

**Status:** accepted (KW-2; `docs/specs/acumenwright-rename/plan.md`, D2 and D4 to D6) · **Date:** 2026-12-27 ·
**Builds on:** ADR-0052, ADR-0162, ADR-0169

## Context

The engine was renamed from RAG_Wright to AcumenWright. Products import the old name, ontology files hold its address,
and databases, paused agent runs and other programs hold names made from it. Renaming all of them would break code or put
saved data out of reach.

## Decision

1. **`import rag_wright.x` returns the module `acumenwright.x` itself**, not a copy, through a finder in
   `src/rag_wright.py`. Old and new imports therefore give the same classes. It warns, and goes at 1.0.
2. **Ontology files with the old address are read with no end date.** `read_pack` turns the address into the new one, so
   every ontology file or stored piece of one is read through it. New files are written with the new address.
3. **Capability ids are written with the new name**; an old one is accepted and rewritten.
4. **A name that is saved in data or read by another program keeps its old text.** The list, with a reason for each, is
   `KEPT` in `tests/arch/test_old_name_kept.py`, which fails on any other use of the old name in the code.
5. **A checkpointer that allows only listed classes is given the engine's report classes under both paths**, because a run
   saved before the rename names the old one.

6. **`acumenwright` carries the old import name, as one file, and the last `rag-wright` has no files** (KW-3), only the
   dependency on `acumenwright` and the same extras. A product that already depends on `acumenwright` alone still has old
   imports. Tried with pip and uv: with the name in both packages, removing `rag-wright` took it from both; with a folder
   of the old path in `acumenwright` only, pip's upgrade deleted it.

## Consequences

- A type checker cannot follow the old import name, since the modules exist only at run time.
- MCP server names (`acumenwright-<slug>`) did change: a client that names a server has to be updated.
- Code that compares a whole capability id with a string has to use the new one.
- Reading an ontology file with `rdflib` directly instead of `read_pack` misses the engine's terms in an old file.
