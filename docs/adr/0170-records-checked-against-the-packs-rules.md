# ADR-0170: Records are checked against the pack's rules before they are written

**Status:** accepted (RC-1, RC-2; `docs/specs/ontology-rules/plan.md`) · **Date:** 2026-12-26 ·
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

7. **Ingestion checks each document's records together, between extracting and writing**, and reports what broke in
   `DocumentReport.rule_breaches`. A domain's own writer gets the checked records too, still one extraction per unit. A
   rule that cannot work stops the run before the first document. A product that drives `IngestionStages` itself calls
   its `check` and `remove_outdated` stages.
8. **A record is judged as it would be once written**: with the values and links the graph already holds for it, and the
   linked records a rule reads, however many links away. Otherwise a good record is refused because its supplier's
   country, say, came with an earlier document. Only what the rules can reach is read.
9. **A refused record's older copy is removed when this document gave it**, which its `span_id` tells; likewise a link's
   (its own `span_id`, else those of its ends). A copy another document gave stays, and so does one that cites nothing,
   since nothing says whose it is. `check_records` removes nothing: a refused update leaves the record as it was. Where
   documents list what they gave (ADR-0171), the list decides instead of the citation.
10. **What was refused is checked once more when the whole run is written**, since a record may need one that a later
    document gave: the order of the documents does not decide what is refused. Only then are older copies removed.
11. **A property the pack does not list for its type is reported, not refused** (`undeclared_properties`), so a
    misspelt name is seen while products that write extra properties keep working.

## Consequences

- A `document_hook` runs when its own document is written, so before that last check.
- Values are compared as text, numbers and booleans, so `sh:in` lists those and not concept IRIs.
- 5,000 linked records take about 0.3 s, and 0.7 s when a tenth break a rule (measured on a laptop).
  Reading what the graph holds of 5,000 stored records and links adds about 0.2 s.
- In a whole ingest of a 500-row sheet (1,000 records, 50 refused) the check took 0.2 s of 7.6 s, with no model call.
