"""OD-13 (FR-C.8, ADR-0163 decision 6): the review queue a pack improves from while the product runs, and the
ingestion hook that fills it.

- **The queue** is one `OntologyFlag` vertex per term in the workspace's store, keyed by `flag_key` (its family and
  lemma key, as Consolidate's first step keys). `flag_terms` merges each flag into its pending entry (equal key, or,
  given an embedder and a judge, the matcher's `same`), adding its documents, quotes and wordings; a term whose entry
  was rejected (or accepted) is never flagged again. `term_flags` lists the queue; `set_flag_status` records a
  decision (OD-14 applies it). When a document is ingested again or removed, `settle_flags` takes what it no longer
  says out of the pending entries.
- **The flagger** (`ontology_flagger`) is a `build_ingestion(units_hook=...)`: Propose, Ground, Consolidate and Link
  on one document's units against the pack, and every new or uncertain term flagged with its quotes, their chunks
  and its ranked seed parents. The pack is read, never written.

A mention a product's resolver cannot place in the ontology, or a term an agent notices, is flagged with the same
`flag_terms` (`source="unresolved"` or `"agent"`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable, Mapping, Optional, Sequence

from rdflib import Graph

from acumenwright.contracts.ontology_derivation import Evidence, OntologyProposal, ProposedTerm, TermFlag
from acumenwright.evals.ontology import ontology_terms
from acumenwright.ontology.matching import Embed, Judge, Term, TermMatcher, Wording, family, term_key
from acumenwright.ontology.pack_schema import read_pack
from acumenwright.store.arcadedb import FLAG_TYPE, SPAN_TYPE
from acumenwright.store.seam import KgNode

if TYPE_CHECKING:
    from acumenwright.ingestion.given import CleanUp

_NAMESPACE = "urn:acumenwright:flag#"  # Link mints ids for new terms; a flag is keyed by its label, never by these
_EVIDENCE_LIMIT = 10  # quotes kept per entry, the latest flagged: enough to decide on, however often a term recurs


def flag_key(kind: str, label: str, *, lang: str = "en") -> str:
    """What two flags of one term share: the family (concept or property) and the lemma key of the label."""
    return f"{family(kind)}:{term_key(label, lang=lang)}"


def term_flags(ws: Any, *, status: Optional[str] = "pending") -> list[TermFlag]:
    """The workspace's queue: the entries with `status` (None: every entry), most supported first."""
    rows = ws._store.kg_read(FLAG_TYPE, where={"status": status} if status else None)
    flags = [TermFlag.model_validate_json(r["flag"]) for r in rows]
    return sorted(flags, key=lambda f: (-len(f.documents), f.key))


def _write(ws: Any, flags: Sequence[TermFlag]) -> None:
    ws._store.kg_write([KgNode(FLAG_TYPE, "flag_key", {
        "flag_key": f.key, "status": f.status, "source": f.source, "kind": f.kind, "label": f.label,
        "support": len(f.documents), "flag": f.model_dump_json()}) for f in flags])


def set_flag_status(ws: Any, key: str, status: str) -> TermFlag:
    """Record a reviewer's decision on one entry (`pending`, `accepted` or `rejected`)."""
    (row,) = ws._store.kg_read(FLAG_TYPE, where={"flag_key": key})
    flag = TermFlag.model_validate_json(row["flag"]).model_copy(update={"status": status})
    _write(ws, [flag])
    return flag


def _counts(flag: TermFlag) -> dict[str, int]:
    return flag.wording_counts or {flag.label: 1}


def _by_quote(evidence: Sequence[Evidence]) -> dict[tuple, Evidence]:
    return {(e.chunk_id, e.quote): e for e in evidence}


def _merge(entry: TermFlag, flag: TermFlag) -> TermFlag:
    """`flag` joined to `entry`; the label is the most often flagged wording (the entry's on a tie), as Consolidate
    labels a term by its most frequent wording."""
    counts = dict(_counts(entry))
    for w, n in _counts(flag).items():
        counts[w] = counts.get(w, 0) + n
    label = max(counts, key=lambda w: (counts[w], w == entry.label))
    new = _by_quote(flag.evidence)
    wordings = dict.fromkeys([entry.label, *entry.alt_labels, flag.label, *flag.alt_labels])
    return entry.model_copy(update={
        "label": label, "wording_counts": counts,
        "alt_labels": [w for w in wordings if w != label],
        "definition": entry.definition or flag.definition,
        "documents": [*entry.documents, *(d for d in flag.documents if d not in entry.documents)],
        "evidence": [*(e for q, e in _by_quote(entry.evidence).items() if q not in new), *new.values()][
            -_EVIDENCE_LIMIT:],
        "parent_candidates": entry.parent_candidates or flag.parent_candidates,
        "uncertain": entry.uncertain and flag.uncertain})


async def flag_terms(ws: Any, flags: Sequence[TermFlag], *, embed: Optional[Embed] = None,
                     judge: Optional[Judge] = None, lang: str = "en") -> list[TermFlag]:
    """Merge `flags` into the workspace's queue and return the entries they wrote. A flag joins the entry with its
    key, else (with `embed` and `judge`) the entry the matcher calls the same term; a flag whose entry is decided
    (rejected or accepted) is dropped, so a rejected term is never flagged again."""
    entries = {f.key: f for f in term_flags(ws, status=None)}
    keyed = [f.model_copy(update={"key": f.key or flag_key(f.kind, f.label, lang=lang)}) for f in flags]
    unkeyed = [f for f in keyed if f.key not in entries]
    if unkeyed and entries and embed and judge:
        matcher = TermMatcher([Term(e.key, e.kind, e.label, e.definition or "") for e in entries.values()],
                              embed=embed, judge=judge, lang=lang)
        found = await matcher.match([Wording(f.key, f.kind, f.label, f.definition or "") for f in unkeyed])
        same = {m.wording: m.term for m in found if m.term}
        keyed = [f.model_copy(update={"key": same.get(f.key, f.key)}) for f in keyed]
    written: dict[str, TermFlag] = {}
    for f in keyed:
        entry = written.get(f.key) or entries.get(f.key)
        if entry is not None and entry.status != "pending":
            continue
        written[f.key] = _merge(entry, f) if entry else f
    _write(ws, list(written.values()))
    return list(written.values())


def settle_flags(store: Any, cleaned: Mapping[str, "CleanUp"]) -> list[tuple[str, dict]]:
    """Take out of the pending entries what these documents no longer say (`cleaned`: document -> its clean-up): the
    quotes from passages that are gone, the document from the support of a term it no longer names, and the entry once no
    document supports it. A quote whose passage only moved follows it. Decided entries stay as they are. Returns
    `(document, DocumentReport.removed entry)` for each entry changed."""
    out: list[tuple[str, dict]] = []
    texts: dict[str, str] = {}

    def text_of(document: str) -> str:
        if document not in texts:
            texts[document] = "\n".join(r["text"] for r in store.kg_read(
                SPAN_TYPE, where={"document_id": document}, fields=["text"])).casefold()
        return texts[document]

    for row in store.kg_read(FLAG_TYPE, where={"status": "pending"}, fields=["flag_key", "flag"]):
        for _ in range(3):  # an entry that changed under us is read again
            flag = TermFlag.model_validate_json(row["flag"])
            document = next((d for d in cleaned if d in flag.documents or any(_from(e) == d for e in flag.evidence)), None)
            left = flag if document is None else _without_support(flag, cleaned, text_of)
            if left == flag:
                break
            unsupported = bool(flag.documents) and not left.documents
            same = {"flag_key": flag.key, "status": "pending", "flag": row["flag"]}
            if store.kg_delete(FLAG_TYPE, where=same) if unsupported else store.kg_update(
                    FLAG_TYPE, set={"flag": left.model_dump_json(), "support": len(left.documents)}, where=same):
                entry = {"type": FLAG_TYPE, "key": flag.key}
                fewer = [p for p in ("documents", "evidence") if len(getattr(left, p)) < len(getattr(flag, p))]
                if unsupported:
                    out.append((document, entry))
                elif fewer:
                    out.append((document, {**entry, "properties": fewer}))
                break
            again = store.kg_read(FLAG_TYPE, where={"flag_key": flag.key, "status": "pending"},
                                  fields=["flag_key", "flag"])
            if not again:
                break  # decided meanwhile
            row = again[0]
    return out


def _from(evidence: Evidence) -> Optional[str]:
    """The document a quote is from (a span or chunk id starts with it); None when the quote names neither."""
    cited = evidence.span_id or evidence.chunk_id
    return cited.rsplit(":", 2)[0] if cited else None


def _without_support(flag: TermFlag, cleaned: Mapping[str, "CleanUp"], text_of: Callable[[str], str]) -> TermFlag:
    """`flag` without what these documents no longer say; `text_of` gives a document's text as it is now, casefolded."""
    evidence, lost = [], set()
    for e in flag.evidence:
        document = _from(e)
        done = cleaned.get(document or "")
        if done is not None and e.span_id in done.moved:
            span_id = done.moved[e.span_id]
            e = e.model_copy(update={"span_id": span_id, "chunk_id": span_id.rsplit("#", 1)[0]})
        if done is None or (e.span_id in done.now if e.span_id else e.chunk_id in {s.rsplit("#", 1)[0] for s in done.now}):
            evidence.append(e)
        else:
            lost.add(document)
    quoted = {_from(e) for e in evidence}
    wordings = [w.casefold() for w in (flag.label, *flag.alt_labels)]

    def supports(document: str) -> bool:
        done = cleaned.get(document)
        if done is None or document in quoted:
            return True
        if done.whole:
            return False
        named_before = document in lost or any(w in done.lost_text.casefold() for w in wordings)
        return not named_before or any(w in text_of(document) for w in wordings)

    return flag.model_copy(update={"evidence": list(_by_quote(evidence).values()),
                                   "documents": [d for d in flag.documents if supports(d)]})


def _flag(term: ProposedTerm, document: str, chunk_of: dict[str, str], *, uncertain: bool,
          source: str = "derived") -> TermFlag:
    return TermFlag(kind=term.kind, label=term.label, alt_labels=term.alt_labels, definition=term.definition,
                    source=source, uncertain=uncertain, documents=[document],
                    parent_candidates=[p for p in term.parent_candidates or [term.parent]
                                       if p and not p.startswith(_NAMESPACE)],
                    evidence=[Evidence(unit_id=e.unit_id, span_id=e.span_id, quote=e.quote,
                                       chunk_id=chunk_of.get(e.span_id or "")) for e in term.evidence])


async def _link(units: Sequence[Any], seed_terms: Sequence[Term], document: str, *, model: str, structured: Any,
                embed: Embed, judge: Judge, decide: Any, sheets: bool = True, prompt: Optional[str] = None) -> OntologyProposal:
    """Propose, Ground, Consolidate and Link on one document's units against the pack's terms (with `sheets`,
    Propose is shown the pack's nearest terms and reuses their labels; `prompt` replaces Propose's instruction)."""
    from acumenwright.ontology.derivation import consolidate_terms, ground_terms, link_terms, propose_terms

    candidates = await propose_terms(units, model=model, structured=structured,
                                     seed=seed_terms if sheets else (), embed=embed, prompt=prompt)
    grounded = ground_terms(candidates, units)[0]
    terms = await consolidate_terms(grounded, document_of={u.index: document for u in units}, embed=embed,
                                    judge=judge) if grounded else []
    if not terms:
        return OntologyProposal(namespace=_NAMESPACE)
    return await link_terms(terms, seed_terms, namespace=_NAMESPACE, embed=embed, judge=judge, place=decide)


def ontology_flagger(seed: Sequence[str], *, embed: Optional[Embed] = None, judge: Optional[Judge] = None,
                     decide: Any = None, structured: Any = None, model: Optional[str] = None):
    """A `build_ingestion(units_hook=...)` that flags, per document, the terms its units name and the pack (`seed`,
    `.ttl` paths) does not cover. Defaults: the workspace's embedder, `jev_judge()`, `jev_decide()` for placement and
    the workspace's structured-reasoning model for Propose. About one Propose call per unit and a few decision-model
    calls per term."""
    graph = Graph()
    for path in seed:
        read_pack(path, into=graph)
    seed_terms = ontology_terms(graph)

    async def hook(ws: Any, document: Any, units: list) -> None:
        from acumenwright.models.profiles import ModelRole
        from acumenwright.ontology.derivation import jev_decide
        from acumenwright.ontology.matching import jev_judge

        if not units:
            return
        emb = embed or (lambda texts: ws.embedder.encode_batch(texts)[0])
        jud, dec = judge or jev_judge(), decide or jev_decide()
        doc = document.source_doc_id
        proposal = await _link(units, seed_terms, doc, model=model or ws.model_id(ModelRole.STRUCTURED_REASONING),
                               structured=structured, embed=emb, judge=jud, decide=dec)
        if not (proposal.new_terms or proposal.uncertain):
            return
        chunk_of = {s.span_id: s.parent_chunk_id for u in units for s in u.spans}
        await flag_terms(ws, [*(_flag(t, doc, chunk_of, uncertain=False) for t in proposal.new_terms),
                              *(_flag(t, doc, chunk_of, uncertain=True) for t in proposal.uncertain)],
                         embed=emb, judge=jud)

    return hook


__all__ = ["FLAG_TYPE", "flag_key", "flag_terms", "ontology_flagger", "set_flag_status", "settle_flags",
           "term_flags"]
