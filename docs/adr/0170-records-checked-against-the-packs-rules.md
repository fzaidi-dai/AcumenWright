# ADR-0170: Records are checked against the pack's rules before they are written

**Status:** accepted (RC-1; ingestion follows in RC-2, `docs/specs/ontology-rules/plan.md`) · **Date:** 2026-12-26 ·
**Builds on:** ADR-0066, ADR-0117, ADR-0124

## Context

A pack is the source of truth for a domain's constraints (ADR-0066), but the engine read only its record types. Rules
written as SHACL shapes had no effect unless a product wrote its own check (gap G10).

## Decision

1. **`check_records` checks records with the pack's shapes and writes nothing.** A tool or a writer calls it, then writes
   what it returns. `pyshacl` (Apache 2.0) does the checking; it is pure Python and brings `owlrl`,
   `html5rdf`, `prettytable` and `wcwidth`.
2. **The shape's severity decides.** A violation keeps the record out with its links, a warning marks it `AMBIGUOUS`, an
   info only reports. The author of the ontology knows which rules are certain. In the contracts project, rules that
   depended on a weak label would have refused correct facts.
3. **Refusing repeats until nothing changes**, since a record that needs a refused record or link breaks its own rule.
4. **A link's own values are checked too.** RDF, which SHACL reads, has no place for them, so for the check a link is a
   small record: its values and its two ends (`eng:from`, `eng:to`). A refused link leaves both its records. The graph
   is stored as before.
5. **A shape applies when it targets a record or link type the pack declares**, by its declaration, the class it `eng:declares` or a
   parent. A path is matched by its last part, so a pack needs no second mapping. Other shapes are left alone, and named
   in a warning, because products already keep shapes in a pack for their own checks.
6. **A rule that cannot work is refused when the pack is read**: a malformed one, one that reads a name its target does
   not list, or one in SPARQL or JavaScript. For this, a link type with rules on its values lists its properties with
   `eng:kgProperty`, as a record type does. That list is used only for the check, and a link type without such rules
   needs none. A rule that silently never applies is worse than none.

## Consequences

- A rule sees only the records given together, not the graph. A minimum number of links must be met in one call.
- Values are compared as text, numbers and booleans, so `sh:in` lists those and not concept IRIs.
- 5,000 linked records take about 0.3 s, and 0.7 s when a tenth break a rule (measured on a laptop).
