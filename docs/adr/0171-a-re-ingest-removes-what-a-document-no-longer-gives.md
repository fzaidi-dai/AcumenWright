# ADR-0171: A re-ingest removes what a document no longer gives

**Status:** accepted (RI-1; `docs/specs/ontology-rules/reingest.md`) · **Date:** 2026-12-26 ·
**Builds on:** ADR-0124, ADR-0142, ADR-0170

## Context

Ingesting a changed document added the new version and removed nothing of the old one, so search and answers could cite
text the document no longer contained. A record holds one citation, its last writer's, so it cannot tell whether another
document also gives the record, and deleting by citation could lose what that document still says.

## Decision

1. **Each reading of a document is a version with a list of what it gave**: every record and link, with its values, in
   the engine's own `GivenRecord` type. The list is written before the records, so no record is ever on no list. It is
   not a link from the `Document` node, because a product that follows all of a record's links would find it.
2. **Removal is the end of the run**, after every document is written and the refused records are checked again. A record,
   link or value goes when only earlier versions gave it, counting every document's list. The old lists go last, so a
   clean-up that stops is done again by the next ingest.
3. **Only a complete reading removes anything.** A page not read, a passage not indexed or extracted, a table row lost, a
   new version with no text or no record: everything stays and `DocumentReport.not_removed` says why.
4. **A record stays, and is reported, when another document gave it or a record another document gave is linked to it.**
   The second stays listed, so the next ingest tries again. A value changed since the document was read stays too.
5. **An embedded file no longer in its parent is removed as a whole document**, unless one of the new version's files
   could not be read, since it may be that one.
6. **A rule check leaves out what is on its way out**: a value or link only the document's earlier version gave does not
   count for or against a rule.
7. **On by default with the engine's writer; a product with its own `writer` turns it on** (`remove_outdated=True`), since
   the list says what the extractor gave, and only the product knows whether its writer stores that.
8. **A citation stands in for a list only for a document that has none.**

## Consequences

- What a product's own step wrote is never removed. When it cites a removed passage, or was linked to a removed record,
  `DocumentReport.kept` lists it. The entity graph (`write_graph`), which a `document_hook` writes, is such a product's.
- The list costs about as much as writing the records: 0.7 ms each on a laptop. Cleaning up after 2,000 records
  took 0.4 s, and the same with 20,000 other records listed.
- Ontology terms accepted on a passage move with it when its text is unchanged.
- `kg_update` can now set a field to `None`. It never did, though the docs said so.
- The document id decides what is a new version of what. Two sources of one run with the same id remove nothing. In
  separate runs the later one replaces the earlier, so a product whose file names repeat sets `IngestSource(doc_id=...)`.
- A run removes nothing of a document once a newer reading of it has started.
- Until RI-2, a record another document also gives keeps its citation, which may be of a removed passage; `kept` lists it.
