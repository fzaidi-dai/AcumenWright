"""What a person corrected: never overwritten or removed by an ingest (ADR-0171, RI-3).

Each corrected value is an entry of its own in the lists of what gave each record (`GivenRecord`), under `PERSON` instead
of a document, so everything that asks who gives a record or a value finds it, and two people never overwrite each
other's. It says who set the value, when, and what the documents say instead, so it can be undone."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from typing import Any, Iterable, Optional, Union

from acumenwright.ingestion.given import (_REMOVED, CORRECTED, PERSON, CleanUp, GivenRecords, Reading, _batches, _Item,
                                        _item, _items_of, _latest, _named_by_a_person, _same)
from acumenwright.ontology.rules import PackRules, RuleCheck, load_pack_rules
from acumenwright.ontology.rules_in_store import read_stored
from acumenwright.store.arcadedb import GIVEN_TYPE
from acumenwright.store.seam import KgEdge, KgNode

_VERSION = "~"  # how each correction's version starts: it sorts after every document's, so what a person says wins
_TRIES = 10  # how often a change is made again when another person changes the same value meanwhile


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


class Corrections:
    """The corrections of one workspace's store."""

    def __init__(self, store: Any) -> None:
        self.store = store
        self.given = GivenRecords(store)

    def rows(self, subjects: Optional[Iterable[str]] = None) -> dict[str, dict[str, dict]]:
        """The corrections, `{subject: {property: list entry}}`; of `subjects` only, or all."""
        where, found = {"document_id": PERSON, "kind": "correction"}, defaultdict(dict)
        for some in [{}] if subjects is None else [{"subject": keys} for keys in _batches(subjects)]:
            for r in self.given.rows(where={**where, **some}):
                [p] = r["properties"]
                found[r["subject"]][p] = r
        return found

    def _rows_of(self, extractions: list) -> dict[str, dict[str, dict]]:
        """The corrections of these records and links. Usually there are none, for the price of one read; a product may
        run the write stage with its own writer and no store."""
        if self.store is None or not self.store.kg_read(GIVEN_TYPE, where={"document_id": PERSON, "kind": "correction"},
                                                        fields=["given_key"], limit=1):
            return {}
        return self.rows(_items_of(extractions))

    def _write(self, rows: Iterable[dict]) -> None:
        nodes = []
        for r in rows:
            [p] = r["properties"]
            node = self.given.row(PERSON, _VERSION + p, "correction", r["subject"], r["thing"], r["properties"])
            nodes.append(replace(node, props={**node.props, "correction": json.dumps(r["correction"], default=str)}))
        self.store.kg_write(nodes)

    def _set(self, item: _Item, values: dict) -> None:
        for target in self.given.targets(item):
            self.store.kg_update(item.thing["type"], set=values, where=target)

    def _set_corrected(self, item: _Item, values: dict) -> dict[str, dict]:
        """Set `values`, then what another person recorded for any of them meanwhile. Returns the corrections there are."""
        for _ in range(_TRIES):
            self._set(item, values)
            rows = self.rows([item.subject])[item.subject]
            values = {p: rows[p]["properties"][p] for p, v in values.items()
                      if p in rows and not _same(v, rows[p]["properties"][p])}
            if not values:
                break
        return rows

    # --- by a person ---

    def correct(self, record: Union[KgNode, KgEdge], *, by: str, note: Optional[str] = None,
                rules: Optional[PackRules] = None) -> None:
        item = _named_by_a_person(record, by)
        name = f"{item.thing['type']} {item.named['key']!r}"
        if not item.props:
            raise ValueError(f"no value to correct on {name}")
        if "span_id" in item.props:
            raise ValueError("`span_id` cites the passage a record came from; it cannot be corrected")
        json.dumps(item.props)  # a value the store cannot hold raises here, before anything is written
        stored = self.given.stored(item)  # before the corrections are read, or another's would pass for the value before
        if stored is None:
            why = ": it was rejected; `undo_rejection` first" if self.given.rejected([item]) else ""
            raise ValueError(f"no {name} in this workspace{why}")
        if rules is not None:
            self._check(record, item, stored, rules)
        subject = item.subject
        listed, there = _latest(self.given.givers([subject])[subject]), self.rows([subject])[subject]
        at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        dropped = any(r["correction"]["dropped"] for r in there.values())
        new = {}
        for p, v in item.props.items():
            earlier = there[p]["correction"] if p in there else {
                "before": stored.get(p), "listed": p in listed, "documents": {}, "dropped": dropped}
            new[p] = {"subject": subject, "thing": item.thing, "properties": {p: v},
                      "correction": {**earlier, "by": by, "at": at, "note": note}}
        for _ in range(_TRIES):
            self._write(new.values())  # first, so an ingest that writes meanwhile puts the value back (`restore`)
            if new.keys() <= self._set_corrected(item, item.props).keys():
                break  # else another person undid it meanwhile, and may have set the old value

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
        subject = item.subject
        rows = self.rows([subject])[subject]
        undone = {p: r for p, r in rows.items() if p in item.props or not item.props}
        if not undone:
            raise ValueError(f"no correction of {item.thing['type']} {item.named['key']!r} to undo")
        if self.given.rejected([item]):
            raise ValueError(f"{item.thing['type']} {item.named['key']!r} was rejected; `undo_rejection` first")
        item = _Item(next(iter(rows.values()))["thing"], {})  # its keys as they are stored
        gives = [r for r in self.given.givers([subject])[subject] if r["document_id"] != PERSON]
        for r in gives:  # a list written since says the corrected value: say again what its document gave
            says = {p: c["correction"]["documents"][r["document_id"]] for p, c in undone.items()
                    if r["document_id"] in c["correction"]["documents"]}
            if says:
                self.store.kg_update(GIVEN_TYPE, set={"properties": json.dumps({**r["properties"], **says}, default=str)},
                                     where={"given_key": r["given_key"]})
                r["properties"].update(says)
        for r in undone.values():
            self.store.kg_delete(GIVEN_TYPE, where={"given_key": r["given_key"]})
        if any(r["correction"]["dropped"] for r in undone.values()) and not self.rows([subject])[subject]:
            self._remove(item, gives)
            return
        said = _latest(gives)

        def uncorrected(p: str, c: dict) -> Any:
            if p in said:
                return said[p]
            if gives and (c["listed"] or c["documents"]):
                return None  # it came from a document that no longer gives it
            return [c["before"], *c["documents"].values()][-1]  # no list says: a product's own value, or its own writer

        self._set_corrected(item, {p: uncorrected(p, r["correction"]) for p, r in undone.items()})

    def _remove(self, item: _Item, gives: list[dict]) -> None:
        """Remove a record or link that only its correction kept."""
        done, replaced = CleanUp(), {r["document_id"]: _REMOVED for r in gives}
        if item.is_link:
            self.given.remove_links([item], PERSON, replaced, done)
        else:
            self.given.remove_records({item.subject: item}, PERSON, replaced, done)
        for doc_id in replaced:  # what stayed for its sake goes now, or with the next ingest of a document still here
            if not self.store.kg_read(GIVEN_TYPE, where={"document_id": doc_id, "kind": "document"},
                                      fields=["given_key"], limit=1):
                self.given.clean_up(Reading(doc_id, _REMOVED), {doc_id: _REMOVED})

    def list(self, type: Optional[str] = None, key: Any = None) -> list[Correction]:
        found = []
        for p, row in ((p, row) for rows in self.rows().values() for p, row in rows.items()):
            named, c = _Item(row["thing"], {}).named, row["correction"]
            if type in (None, named["type"]) and (key is None or str(key) == named["key"]):
                found.append(Correction(named["type"], named["key"], p, row["properties"][p], c["by"], c["at"], c["note"],
                                        c["before"], c["documents"]))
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
            subject = _item(record).subject
            if subject not in rows:
                return record
            values = _latest(rows[subject].values(), empty=True)
            says[subject].update({p: v for p, v in record.props.items() if p in values})
            return replace(record, props={**{p: v for p, v in record.props.items() if p not in values},
                                          **{p: v for p, v in values.items() if v is not None and p in record.props}})

        out = [x.model_copy(update={"nodes": [corrected(n) for n in x.nodes], "edges": [corrected(e) for e in x.edges]})
               for x in extractions]
        kept = []
        for subject, of_record in rows.items():
            for p, row in of_record.items():
                self._note(row, p, doc_id, says[subject])
            differs = {p: v for p, v in says[subject].items() if not _same(v, of_record[p]["properties"][p])}
            if differs:
                kept.append({**_Item(row["thing"], {}).named, "properties": sorted(differs), "reason": CORRECTED,
                             "document_says": differs})
        return out, kept

    def _note(self, row: Optional[dict], p: str, doc_id: str, says: dict) -> None:
        """Note on the correction of `p` what the document says now, which is nothing for a value it no longer gives."""
        for _ in range(_TRIES):
            if row is None:
                return  # undone meanwhile
            c = row["correction"]
            documents = {d: v for d, v in c["documents"].items() if d != doc_id}
            documents |= {doc_id: says[p]} if p in says else {}  # the latest last
            if self.given.update_correction(row, {**c, "documents": documents, "dropped": False}):
                return
            row = self.rows([row["subject"]])[row["subject"]].get(p)

    def restore(self, doc_id: str, extractions: list) -> None:
        """Set the corrected values again on what was just written: one may have been corrected since `apply` looked."""
        rows = self._rows_of(extractions)
        for record in [r for x in extractions for r in (*x.nodes, *x.edges)] if rows else ():
            item = _item(record)
            of_record = rows.get(item.subject, {})
            late = {p: v for p, v in item.props.items()
                    if p in of_record and not _same(v, of_record[p]["properties"][p])}
            if late:
                self._set_corrected(item, {p: of_record[p]["properties"][p] for p in late})
            for p in late:
                self._note(of_record[p], p, doc_id, late)


def correct_record(ws: Any, record: Union[KgNode, KgEdge], *, by: str, note: Optional[str] = None) -> None:
    """Set values a person corrected on a stored record or link, and remember who and when. `record` names it (its key,
    or a `KgEdge`'s ends) and carries only the values to set; None clears one. No later ingest overwrites these values or
    removes the record: `DocumentReport.kept` lists each one the document says differently. The rest of the record goes on
    following its documents. `by`: who, as your product names people. Raises `ValueError`, and changes nothing, for a
    record that is not there, a property neither the pack nor the record has, or a value that breaks an `sh:Violation`
    rule of the pack, for `span_id`, the record's citation, and for a type the engine writes itself (`Document`); `TypeError` for a value that is not JSON."""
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
