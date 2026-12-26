# Checking records against the ontology's rules (gap G10)

Approved 2026-12-26. Implements SPEC FR-S.4 (provenance and confidence on graph facts) and ADR-0066 (constraints live in
the ontology). Closes G10 in `docs/domain-adaptation/_engine-gaps.md`.

## Why

A pack can hold rules, such as "a tensile result needs a unit and a value above zero", written in SHACL, the standard
language for them. Ingestion never reads them, so a record that breaks a rule is written like any other. A product has to
write its own check in its extractor or writer.

## What changes

Before a document's records are written, the engine checks them against the pack's rules. The rule's own SHACL severity
decides what happens, so the person who writes the ontology decides how strict each rule is:

| Severity | What the engine does |
|---|---|
| `sh:Violation` (SHACL's default) | leaves the record, and every link to or from it, out of the graph, and reports why |
| `sh:Warning` | writes the record marked `AMBIGUOUS`, and reports it |
| `sh:Info` | writes the record unchanged, and reports it |

- The same holds for a link and its own values: a refused link leaves the records at both ends (added 2026-12-26). A
  link type with such rules lists its properties, so a misspelt name in a rule is caught.
- Only rules for record and link types the pack declares apply. A pack with none behaves as it does today.
- A record is judged with what the graph already holds of it and around it, a refused record's older copy from the same
  document is removed, and a property the pack does not list is reported (added 2026-12-26).
- No model is called.
- The severities are there because of what the contracts project learned: rules resting on an unreliable label would have
  penalized correct facts, so it ignores them.

**Not covered:** a wrong value that still meets the rules; a rule across several documents; the wording of an answer.

## Tasks

| Id | Task | Verified by | Status |
|---|---|---|---|
| RC-1 | **The checker.** A public function takes records and returns those that may be written and what broke which rule. Adds `pyshacl` (Apache 2.0) | tests on each severity, links, a rule that cannot work refused when read; a live check of written records | done 2026-12-26 |
| RC-2 | **Ingestion runs it** on every document before writing, and the report says what was refused, marked or noted | pipeline tests; a live ingest | done 2026-12-26 |
| RC-2b | **A re-ingest removes what a document no longer holds**: once the new version is written, the old version's passages and the records that cite them go. It deletes data, so its exact rules (a record a person corrected, one other documents also give) are agreed before it is built | live re-ingest of a changed document | design in progress |
| RC-3 | **Proof and docs.** Rules in an example, a bad record refused in a live run, the time it adds measured, G10 closed, the ontology guide, the skills, `positioning.md` and article A1 updated | live run | todo |

Then the engine is renamed KnowWright (its own plan), and article A1 is published under that name.
