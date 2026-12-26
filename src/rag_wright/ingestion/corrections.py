"""What a person corrected: never overwritten or removed by an ingest (ADR-0171, RI-3).

A correction is an entry of its own in the lists of what gave each record (`GivenRecord`), under `PERSON` instead of a
document, so everything that asks who gives a record or a value finds it. It says who set each value, when, and what the
documents say instead, so it can be undone."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from typing import Any, Iterable, Optional, Union

from rag_wright.ingestion.given import (_REMOVED, CORRECTED, PERSON, CleanUp, GivenRecords, Reading, _batches, _Item,
                                        _latest, _LINK_FIELDS, _same, _subject, _thing_subject)
from rag_wright.ontology.rules import PackRules, RuleCheck, load_pack_rules
from rag_wright.ontology.rules_in_store import read_stored
from rag_wright.store.arcadedb import GIVEN_TYPE
from rag_wright.store.seam import KgEdge, KgNode

_VERSION = "~"  # sorts after every document's version: what a person says wins


@dataclass(frozen=True)
class Correction:
    """One value a person set. `key` is `from -> to` for a link; `before` the value it replaced; `documents` what each
    document ingested since says instead."""

    type: str
    key: str
    property: str
    value: Any
    by: str
    at: str  # ISO 8601, UTC
    note: Optional[str] = None
    before: Any = None
    documents: dict[str, Any] = field(default_factory=dict)


def _item(record: Union[KgNode, KgEdge]) -> _Item:
    if isinstance(record, KgEdge):
        return _Item({f: getattr(record, f) for f in _LINK_FIELDS}, dict(record.props))
    values = {p: v for p, v in record.props.items() if p != record.key_field}
    return _Item({"type": record.type, "key_field": record.key_field, "key": record.props.get(record.key_field)}, values)


def _subject_of(item: _Item) -> str:
    return _thing_subject(item.thing) if item.is_link else _subject(item.thing["type"], item.thing["key"])


class Corrections:
    """The corrections of one workspace's store."""

    def __init__(self, store: Any) -> None:
        self.store = store
        self.given = GivenRecords(store)

    def rows(self, subjects: Optional[Iterable[str]] = None) -> dict[str, dict]:
        """The corrections, `{subject: list entry}`; of `subjects` only, or all."""
        if subjects is None:
            rows = self.given.rows(where={"document_id": PERSON})
        else:
            rows = [r for some in _batches(subjects)
                    for r in self.given.rows(where={"document_id": PERSON, "subject": some})]
        return {r["subject"]: r for r in rows}

    def _rows_of(self, extractions: list) -> dict[str, dict]:
        """The corrections of these records and links. Usually there are none, for the price of one read; a product may
        run the write stage with its own writer and no store."""
        if self.store is None or not self.store.kg_read(GIVEN_TYPE, where={"document_id": PERSON},
                                                        fields=["given_key"], limit=1):
            return {}
        return self.rows({_subject_of(_item(r)) for x in extractions for r in (*x.nodes, *x.edges)})

    def _write(self, row: dict) -> None:
        node = self.given.row(PERSON, _VERSION, "correction", row["subject"], row["thing"], row["properties"])
        self.store.kg_write([replace(node, props={**node.props, "correction": json.dumps(row["correction"], default=str)})])

    def _stored(self, item: _Item) -> Optional[dict]:
        """The values the graph holds of the record or link; None when it is not there."""
        for target in self.given.targets(item):
            for row in self.store.kg_read(item.thing["type"], where=target):
                return row
        return None

    def _set(self, item: _Item, values: dict) -> None:
        for target in self.given.targets(item):
            self.store.kg_update(item.thing["type"], set=values, where=target)

    # --- by a person ---

    def correct(self, record: Union[KgNode, KgEdge], *, by: str, note: Optional[str] = None,
                rules: Optional[PackRules] = None) -> None:
        item = _item(record)
        name = f"{item.thing['type']} {item.named['key']!r}"
        if not by.strip():
            raise ValueError("say who corrected it: `by` is empty")
        if not item.props:
            raise ValueError(f"no value to correct on {name}")
        if "span_id" in item.props:
            raise ValueError("`span_id` cites the passage a record came from; it cannot be corrected")
        json.dumps(item.props)  # a value the store cannot hold raises here, before anything is written
        stored = self._stored(item)
        if stored is None:
            raise ValueError(f"no {name} in this workspace")
        if rules is not None:
            self._check(record, item, stored, rules)
        subject = _subject_of(item)
        listed = _latest(self.given.givers([subject])[subject])
        row = self.rows([subject]).get(subject) or {
            "subject": subject, "thing": item.thing, "properties": {}, "correction": {"values": {}, "dropped": False}}
        at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for p in item.props:
            earlier = row["correction"]["values"].get(p, {"before": stored.get(p), "listed": p in listed, "documents": {}})
            row["correction"]["values"][p] = {**earlier, "by": by, "at": at, "note": note}
        row["properties"].update(item.props)
        self._write(row)  # first, so an ingest that writes meanwhile puts the value back (`restore`)
        self._set(item, item.props)

    def _check(self, record: Union[KgNode, KgEdge], item: _Item, stored: dict, rules: PackRules) -> None:
        """Refuse a correction every later ingest would refuse, or of a property that is not there."""
        def judged(one: Union[KgNode, KgEdge]) -> RuleCheck:
            nodes, edges = ([], [one]) if item.is_link else ([one], [])
            return rules.check(nodes, edges, stored=read_stored(self.store, rules, nodes, edges))

        checked = judged(record)
        if unknown := [p for names in checked.undeclared.values() for p in names if p not in stored]:
            raise ValueError(f"the pack does not list {', '.join(unknown)} for {item.thing['type']}, and the record has none")
        as_it_is = {} if item.is_link else {record.key_field: item.thing["key"]}
        already = {(b.rule, b.name) for b in judged(replace(record, props=as_it_is)).breaches}
        for b in checked.breaches:
            if b.severity == "violation" and (b.name in item.props or (b.rule, b.name) not in already):
                raise ValueError(f"the correction breaks a rule of the pack: {b.message}")

    def undo(self, record: Union[KgNode, KgEdge]) -> None:
        item = _item(record)
        subject = _subject_of(item)
        row = self.rows([subject]).get(subject)
        undone = {} if row is None else {p: row["correction"]["values"][p] for p in item.props or row["properties"]
                                         if p in row["properties"]}
        if not undone:
            raise ValueError(f"no correction of {item.thing['type']} {item.named['key']!r} to undo")
        gives = [r for r in self.given.givers([subject])[subject] if r["document_id"] != PERSON]
        for r in gives:  # a list written since says the corrected value: say again what its document gave
            says = {p: c["documents"][r["document_id"]] for p, c in undone.items() if r["document_id"] in c["documents"]}
            if says:
                self.store.kg_update(GIVEN_TYPE, set={"properties": json.dumps({**r["properties"], **says}, default=str)},
                                     where={"given_key": r["given_key"]})
                r["properties"].update(says)
        for p in undone:
            del row["properties"][p], row["correction"]["values"][p]
        if row["properties"]:
            self._write(row)
        else:
            self.store.kg_delete(GIVEN_TYPE, where={"given_key": row["given_key"]})
        if row["correction"]["dropped"] and not row["properties"]:
            self._remove(row, gives)
            return
        said = _latest(gives)

        def uncorrected(p: str, c: dict) -> Any:
            if p in said:
                return said[p]
            if gives and (c["listed"] or c["documents"]):
                return None  # it came from a document that no longer gives it
            return [c["before"], *c["documents"].values()][-1]  # no list says: a product's own value, or its own writer

        self._set(_Item(row["thing"], {}), {p: uncorrected(p, c) for p, c in undone.items()})

    def _remove(self, row: dict, gives: list[dict]) -> None:
        """Remove a record or link that only its correction kept."""
        item, done, replaced = _Item(row["thing"], {}), CleanUp(), {r["document_id"]: _REMOVED for r in gives}
        if item.is_link:
            self.given.remove_links([item], PERSON, replaced, done)
        else:
            self.given.remove_records({row["subject"]: item}, PERSON, replaced, done)
        for doc_id in replaced:  # what stayed for its sake goes now, or with the next ingest of a document still here
            if not self.store.kg_read(GIVEN_TYPE, where={"document_id": doc_id, "kind": "document"},
                                      fields=["given_key"], limit=1):
                self.given.clean_up(Reading(doc_id, _REMOVED), {doc_id: _REMOVED})

    def list(self, type: Optional[str] = None, key: Any = None) -> list[Correction]:
        found = []
        for row in self.rows().values():
            named = _Item(row["thing"], {}).named
            if type in (None, named["type"]) and (key is None or str(key) == named["key"]):
                found += [Correction(named["type"], named["key"], p, row["properties"][p], c["by"], c["at"], c["note"],
                                     c["before"], c["documents"]) for p, c in row["correction"]["values"].items()]
        return sorted(found, key=lambda c: (c.at, c.type, c.key, c.property))

    # --- by an ingest ---

    def apply(self, doc_id: str, extractions: list) -> tuple[list, list[dict]]:
        """`extractions` with the corrected values in place of the document's, and what differs, as
        `DocumentReport.kept`. Each correction notes what the document says."""
        rows = self._rows_of(extractions)
        if not rows:
            return extractions, []
        says: dict[str, dict] = defaultdict(dict)

        def corrected(record: Any) -> Any:
            subject = _subject_of(_item(record))
            row = rows.get(subject)
            if row is None:
                return record
            values = row["properties"]
            says[subject].update({p: v for p, v in record.props.items() if p in values})
            return replace(record, props={**{p: v for p, v in record.props.items() if p not in values},
                                          **{p: v for p, v in values.items() if v is not None and p in record.props}})

        out = [x.model_copy(update={"nodes": [corrected(n) for n in x.nodes], "edges": [corrected(e) for e in x.edges]})
               for x in extractions]
        kept = []
        for subject, row in rows.items():
            self._note(row, doc_id, says[subject])
            differs = {p: v for p, v in says[subject].items() if not _same(v, row["properties"][p])}
            if differs:
                kept.append({**_Item(row["thing"], {}).named, "properties": sorted(differs), "reason": CORRECTED,
                             "document_says": differs})
        return out, kept

    def _note(self, row: dict, doc_id: str, says: dict) -> None:
        """Note on the correction what the document says now, which is nothing for a value it no longer gives."""
        values = {}
        for p, c in row["correction"]["values"].items():
            documents = {d: v for d, v in c["documents"].items() if d != doc_id}
            values[p] = {**c, "documents": {**documents, **({doc_id: says[p]} if p in says else {})}}  # the latest last
        noted = {"values": values, "dropped": False}
        if noted != row["correction"]:
            self.given.update_correction(row, noted)

    def restore(self, doc_id: str, extractions: list) -> None:
        """Set the corrected values again on what was just written: one may have been corrected since `apply` looked."""
        rows = self._rows_of(extractions)
        for record in [r for x in extractions for r in (*x.nodes, *x.edges)] if rows else ():
            item = _item(record)
            row = rows.get(_subject_of(item))
            late = {} if row is None else {p: v for p, v in item.props.items()
                                           if p in row["properties"] and not _same(v, row["properties"][p])}
            if late:
                self._set(item, {p: row["properties"][p] for p in late})
                self._note(row, doc_id, late)


def correct_record(ws: Any, record: Union[KgNode, KgEdge], *, by: str, note: Optional[str] = None) -> None:
    """Set values a person corrected on a stored record or link, and remember who and when. `record` names it (its key,
    or a `KgEdge`'s ends) and carries only the values to set; None clears one. No later ingest overwrites these values or
    removes the record: `DocumentReport.kept` lists each one the document says differently. The rest of the record goes on
    following its documents. `by`: who, as your product names people. Raises `ValueError`, and changes nothing, for a
    record that is not there, a property neither the pack nor the record has, or a value that breaks an `sh:Violation`
    rule of the pack, and for `span_id`, the record's citation; `TypeError` for a value that is not JSON."""
    rules = None if ws._config.pack is None else load_pack_rules(ws._config.pack)
    Corrections(ws._store).correct(record, by=by, note=note, rules=rules)


def corrections(ws: Any, type: Optional[str] = None, key: Any = None) -> list[Correction]:
    """The values people corrected, oldest first; of one record or link `type`, and of one `key` (`from -> to` for a
    link). Show one beside the record's citation: the cited passage says what the document said, not the correction."""
    return Corrections(ws._store).list(type, key)


def undo_correction(ws: Any, record: Union[KgNode, KgEdge]) -> None:
    """Take a correction back: the values go back to what the documents say now. `record` as in `correct_record`; the
    properties it names are undone, whatever their values, or all of them when it names none. A record no document gives
    any more, kept only for its correction, is removed. Nothing to undo raises `ValueError`."""
    Corrections(ws._store).undo(record)
