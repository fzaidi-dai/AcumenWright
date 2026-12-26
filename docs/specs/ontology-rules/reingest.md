# Re-ingesting a changed document: what is removed (RC-2b)

**Status:** approved 2026-12-26, with the three recommended decisions. RI-1 done 2026-12-27. RI-2 done 2026-12-27. RI-3 done 2026-12-27. RI-4 done 2026-12-27. Implements SPEC FR-I.5 (idempotent) and FR-Q.6 (no
claim without a citation).

## The problem

`aingest` on a changed document adds the new version and removes nothing of the old one.

| What stays behind today | The harm |
|---|---|
| Passages no longer in the document | search still finds them, and answers cite text the document does not contain |
| Records the document no longer gives | they are read as facts |
| A value the document no longer gives, on a record it still gives (a write sets the values it gets and keeps the rest) | an old value beside new ones |
| An embedded file taken out of its parent | its passages and records stay |

A correction a person made to a record is also lost when the document is ingested again: the write puts the document's
value back.

## What the engine must know first

A record holds one citation, the last writer's. That is not enough to delete safely: if documents A and B both give
supplier S-1, the record cites B, and removing it because B dropped it would lose what A still says.

So each document keeps **a list of what it gave**: every record and link, with the values and the citation it gave. The
list is kept in records of the engine's own (`GivenRecord`), not as links from the `Document` node: a product that follows
all of a record's links would otherwise find them (RuleWright does in three places). With it the engine can tell which records only this document gave, and which value came from where.

## The rules

1. **Removal is the last step of the run**, after every document is written and checked. A run that stops before then has
   removed nothing.
2. **Only a complete reading removes anything.** If the document failed, a passage failed to extract, a page was
   unreadable, table rows were lost, or the new version came out empty, everything old stays and the report says why.
3. **Passages:** those of this document that the new version does not have are removed.
4. **Records only this document gave**, and gives no more, are removed with their links.
5. **Records another document also gave** stay. Values only this document gave are taken off, and the citation moves to a
   document that still gives the record.
6. **Links** follow rules 4 and 5.
7. **An embedded file** no longer in its parent is removed as a whole document, by these same rules.
8. **What a person corrected** is never removed or overwritten; the report lists it (decision 2).
9. **What ingestion did not write** (a product's own step or tool) is never removed. If it cites a removed passage, the
   report lists it, so the product can redo it.
10. **The report lists** everything removed, and everything kept with the reason.

A document ingested before this change has no list. Its citations stand in for one the first time: a record that cites it
is taken as its own, unless a record from another document links to it, in which case it stays and is reported.

## Decisions (approved as recommended, 2026-12-26)

1. **A fact the extractor finds in one run and misses in the next, from unchanged text.** Recommended: the latest complete
   reading wins, so it is removed and listed. Keeping it would also keep every wrong fact an older extractor gave.
2. **How the engine knows a person corrected a record.** Recommended: the product says so, by a new call that sets the
   values and records who and when. Guessing from a changed value would also catch values a product computes, and those
   records would then never be removed.
3. **Who gets this.** Recommended: on by default with the engine's own writer. A product with its own writer turns it on,
   since only it knows what it stores and it may already clean up itself.

## Tasks

| Id | Task | Verified by |
|---|---|---|
| RI-1 | Each document's list of what it gave; its old passages, records, links and embedded files removed after a complete reading; the report (rules 1 to 4, 6, 7, 9, 10) | a changed document ingested again, live; each kind of incomplete reading removes nothing |
| RI-2 | Records several documents give (rule 5), documents from before this change, and `remove_document`, which takes a whole document out by the same rules | two documents that share a record, live, in both orders |
| RI-3 | A person's corrections (rule 8) | a corrected record through a re-ingest that changes it and one that drops it, live |
| RI-4 | A person's rejections: a wrong record or link does not come back. Two people correcting one record at the same moment both keep their correction (added 2026-12-27) | a rejected record and a moved link through re-ingests, and two corrections at one moment, live |

**Checked while building RI-1.** The entity graph (`Entity` and its relationships) is written only by a product's
`document_hook`, so rule 9 applies: it stays, and the report lists what cites a removed passage. Ontology terms accepted
on a passage move with it. The ontology review queue still quotes removed passages:

**The review queue (approved for RI-2, 2026-12-27):** in entries still waiting for a decision, take out quotes from removed passages, and
take out an entry once no document supports it. Decided entries stay as the record of the decision.

**Checked while building RI-2.** Rule 5 moves the citation; the values must move with it. If A says 410 and B, read last,
says 411, then after B drops the record it must say 410 again, or it would cite A for B's number. Two more things a
document from before the lists needs: its values stay and are reported, and records of a type on no list stay, because
a product's own step may have written them. RI-1 could also remove a record that a document without a list still used
through a link; it now stays.
