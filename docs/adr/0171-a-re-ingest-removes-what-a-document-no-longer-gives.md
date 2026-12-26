# ADR-0171: A re-ingest removes what a document no longer gives

**Status:** accepted (RI-1 to RI-3; `docs/specs/ontology-rules/reingest.md`) · **Date:** 2026-12-26 ·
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
8. **A citation stands in for a list only for a document that has none.** On its first complete reading, the records that
   cite it are listed as an earlier version, of the types some list already holds; the rest may be a product's own. Its
   values stay and are reported, since nothing says who set them.
9. **A shared record says what the remaining documents say** (RI-2). Each value that only the removed version gave, the
   citation included, goes back to the latest remaining document's, or is taken off. Leaving the value and moving only
   the citation would have cited a document for something it does not say.
10. **`remove_document` takes a whole document out by the same rules.** For a document from before the lists whose record
    types no list holds, it asks for them before touching anything.
11. **The ontology review queue follows** (RI-2): pending entries lose quotes from removed passages and go once no
    document supports them; a document still supports a term it names. Decided entries stay.
12. **A person's correction is an entry on the same lists** (RI-3), under a name no document can have, so every question
    about who gives a record or a value already finds it. The product records one with `correct_record`; the engine
    cannot tell a correction from any other write. It holds who, when, the value before, and what each document said
    since, so it can be shown and undone.
13. **A corrected value takes the document's place before the rule check**, so the rules judge what will be stored. It is
    set once more after the write, which covers a correction made while a document is being read and a product's own
    writer. This holds with or without `remove_outdated`.
14. **A corrected record no document gives any more stays whole**, with its links and the records they lead to. It loses
    its citation, since the passage is gone.
15. **Each corrected value is an entry of its own** (RI-4), so two people correcting one record at the same moment do not
    lose each other's. After setting a value the engine reads the entries again and sets what was recorded last.
16. **A person's rejection is an entry too** (RI-4), recorded with `reject_record`. The record or link leaves the graph,
    and every ingest leaves it out before the rule check. The documents' lists go on naming it, so undoing the rejection
    gives what they say by then. The entry keeps what no list says: values and links a product's own code wrote.
17. **Neither call takes a type the engine writes itself**, such as `Document`: those are on no list, and every ingest
    writes them again.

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
- A correction is refused when it breaks a rule of the pack or changes `span_id`: every later ingest would refuse the
  first, and the second would cite text the record did not come from.
- When a workspace has no corrections, looking for them costs a document 6 ms. With 100 of them on a document of 2,000
  records it took 0.1 s.
- Rejecting a record took 10 ms, and 0.1 s for one with 2,000 links; bringing that one back took 1.4 s in a workspace
  with 24,000 list entries, which it searches for the record's links.
- Taking out a document that shares 2,000 records with another took 4.2 s, about 2 ms a record.
- Two documents from before the lists that gave the same record: it cites only the last, so it goes when that one drops
  it, unless a record of the other is linked to it. Ingesting the other again brings it back.
