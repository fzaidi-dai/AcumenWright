# Authoring a domain `.ttl` pack

A pack is one Turtle file holding the domain's knowledge: the graph schema, closed value sets, constraints, synonyms
and decision criteria. Code holds mechanism; the pack holds what the domain means (ADR-0066). The engine reads the
schema declarations, in its `eng:` namespace (`https://acumenwright.local/ontology/engine#`), and the rules about the types
they declare; everything else is read by your own capabilities (with `rdflib`), so ingestion and query share one source.

## 1. The graph schema (read by the engine)

```turtle
@prefix eng:  <https://acumenwright.local/ontology/engine#> .
@prefix ex:   <https://example.com/mydomain#> .

ex:RecordNode a eng:KgVertexType ;
    eng:vertexName "Record" ;
    eng:kgProperty "record_id:STRING", "category:STRING", "span_id:STRING", "confidence:STRING" ;
    eng:uniqueIndexOn "record_id" .

ex:RelatesToEdgeDecl a eng:KgStructuralEdge ; eng:edgeName "RELATES_TO" .
```

`acumenwright.pack_sdk.load_kg_schema(path)` reads these; `open_workspace` creates each declared vertex type (with
its properties and unique index) and edge type when absent.

- **Declare every type your extractor writes.** Types are not created on write; a write to an undeclared type fails.
- **Names** of types, properties and links are letters, digits and underscores, not starting with a digit. Words the
  database reserves (`Batch`, `Schema`) are fine; any other name is refused before anything is created.
- **A pack that gains a property** gets it on the existing database the next time a workspace opens. Nothing is
  altered or dropped: a changed property type, or a numeric type over values stored before it, is logged and left
  for you to migrate (a value that does not convert, `'195 GSM'` for a `DOUBLE`, fails its write and dead-letters
  that document).
- **A measurement is a `DOUBLE`.** A Python float is written as a 64-bit double so it filters and compares exactly;
  declare `FLOAT` only for a value meant to stay at 32 bits.
- **Record types carry provenance**: `span_id` and `confidence` (checked by `check_extraction`,
  [KG construction](kg-construction.md#what-the-engine-checks)).
- `eng:EntityNodeType` and `eng:EntityRelationshipType` may label entity-graph types; no engine code reads them.
- The engine's own types (`Chunk`, `Span`, `Entity`, `Relationship`, `Mentions`, `Document`, `EmbeddedIn`,
  `AttachedTo`) are created by the engine, not declared in a pack.

`EngineConfig.pack` takes one file ([engine gap G9](_engine-gaps.md)); `pack=None` gives the engine types only.

## 2. The rules (enforced by the engine)

A rule about a record or link type is a SHACL shape in the same file. Ingestion checks every document's records against
the rules before it writes them (ADR-0170), and the rule's severity decides what happens:

| Severity | A record that breaks the rule |
|---|---|
| `sh:Violation` (the default) | stays out of the graph, with its links |
| `sh:Warning` | goes in marked `AMBIGUOUS`, if it carries a `confidence` |
| `sh:Info` | goes in unchanged |

All three are listed in `DocumentReport.rule_breaches`, with the record, the rule's message and the value.

```turtle
@prefix eng: <https://acumenwright.local/ontology/engine#> .
@prefix lab: <https://example.org/lab#> .
@prefix sh:  <http://www.w3.org/ns/shacl#> .

lab:TestRules a sh:NodeShape ; sh:targetClass lab:Test ;      # lab:Test is declared as an eng:KgVertexType
    sh:property [ sh:path lab:strength ; sh:minCount 1 ; sh:minExclusive 0.0 ;
                  sh:message "a tensile test has a strength above zero" ] ;
    sh:property [ sh:path lab:OF_BATCH ; sh:minCount 1 ;       # a link, by the name it is stored under
                  sh:message "a tensile test is of a batch" ] ;
    sh:property [ sh:path lab:strength ; sh:maxInclusive 1000.0 ; sh:severity sh:Warning ;
                  sh:message "woven cotton rarely holds more than 1000" ] .
```

- **Use `sh:Violation` only for what is certainly wrong.** A rule that rests on a label your extractor often gets wrong
  would refuse correct facts; make that a warning.
- **Write a message** a person who knows the domain can act on; it is what the report shows.
- **`sh:path` names a property or link by its last part**, which must be the name in `eng:kgProperty` or `eng:edgeName`.
  A name the pack does not declare stops the run before the first document, and so does a malformed rule.
- **A link's own values** can have rules too: target the edge's declaration, and list its properties there with
  `eng:kgProperty`.
- **A record is judged with what the graph already holds** of it and of the records its links lead to. One refused for
  want of a record that a later document of the run gives is checked again at the end.
- **A rule that targets no type the pack declares is not applied**, and a warning in the log names it.
- **Not supported:** rules in SPARQL or JavaScript. **Not caught:** a wrong value that still meets the rules.
- **A tool or script of yours that writes records** checks them the same way with `check_records(ws, nodes, edges)`
  before `kg_write`; a plain `kg_write` checks nothing.

`examples/ontology_rules.py` runs all of this on one lab sheet, with no model.

## 3. Knowledge your capabilities read

- **Closed value sets**: your own classes or SKOS concepts, the vocabulary classifiers classify into and
  extraction targets.
- **Synonyms and roll-ups**: `skos:altLabel`, `skos:broader`.
- **Entity rules**: your role words and company forms, read into `EntityRules`
  ([Entity resolution](entity-resolution.md)).
- **Decision criteria** for a decision model: a criterion per option, an option order and one instructions string,
  read with a few lines of `rdflib` ([G7](_engine-gaps.md)) into the questions sent to `jev_decision`
  ([Classification and decision models](classification-and-decision-models.md)). Include a `none` option.

```turtle
@prefix ex:   <https://example.com/mydomain#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

ex:sampleRoleQuestion ex:questionInstructions "For each numbered candidate, decide what it is in this record." .
ex:role_batch_id a ex:SampleRole ; skos:prefLabel "batch_id" ; ex:roleOrder 0 ;
    ex:decisionCriterion "the identifier of the production batch the record describes" .
ex:role_none     a ex:SampleRole ; skos:prefLabel "none" ; ex:roleOrder 1 ;
    ex:decisionCriterion "none of these" .
```

## Starting from an existing ontology (a bridge pack)

Keep the domain's own ontology untouched as the authority for meaning, and put a bridge `.ttl` beside it: each stored
class becomes an `eng:KgVertexType` (with a unique key and the provenance properties), each traversed object
property an `eng:KgStructuralEdge`, and annotation constraints become SHACL shapes that target the bridge's types, in
the bridge itself: the engine reads one file, so shapes in a separate one are for your own code to check. Generate the
bridge from the ontology plus a small reviewed mapping table, with a CI check that regenerates, diffs and fails on any
change. `EngineConfig.pack` takes the bridge.

## No drift

Where a consumer needs a form the ontology cannot express (a prompt overlay), generate it from the pack and have CI
fail on any difference; never hand-copy knowledge into code.

Worked examples: `examples/quickstart_data/pack.ttl` (one `ReportSection` record type) and
`tests/journey/incidents_pack.ttl` (`Incident`, `System`, an `AFFECTS` edge) show the schema only, and
`examples/ontology_rules_data/pack.ttl` adds rules; the RuleWright reference repository shows every section. Next: [KG construction](kg-construction.md).
