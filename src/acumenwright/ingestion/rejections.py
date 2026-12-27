"""What a person rejected: a record or link that is wrong, and that no ingest brings back (ADR-0171, RI-4).

A rejection is an entry in the lists of what gave each record (`GivenRecord`), under `PERSON` like a correction. The
documents' own lists go on naming what they give, so a rejection can be undone with what they say by then."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from typing import Any, Iterable, Iterator, Optional, Union

from acumenwright.ingestion.given import (PERSON, GivenRecords, _batches, _document_of, _Item, _item, _items_of,
                                        _latest, _named_by_a_person, _subject, _values)
from acumenwright.ontology.rules import PackRules, load_pack_rules
from acumenwright.ontology.rules_in_store import read_stored
from acumenwright.store.arcadedb import DOCUMENT_TYPE, ENTITY_TYPE, GIVEN_TYPE, SPAN_TYPE
from acumenwright.store.seam import Contains, KgEdge, KgNode

_ENGINE_KEYS = {SPAN_TYPE: "span_id", DOCUMENT_TYPE: "doc_id", ENTITY_TYPE: "entity_id"}


@dataclass(frozen=True)
class Rejection:
    """One record or link a person rejected. `key` is `from -> to` for a link; `values` what it held; `documents` those
    that still give it."""

    type: str
    key: str
    by: str
    at: str  # ISO 8601, UTC
    note: Optional[str] = None
    values: dict[str, Any] = field(default_factory=dict)
    documents: list[str] = field(default_factory=list)


class Rejections:
    """The rejections of one workspace's store."""

    def __init__(self, store: Any) -> None:
        self.store = store
        self.given = GivenRecords(store)

    def rows(self, subject: Optional[str] = None) -> list[dict]:
        where = {"document_id": PERSON, "kind": "rejection"}
        return self.given.rows(where=where if subject is None else {**where, "subject": subject})

    def _write(self, item: _Item, rejection: dict) -> None:
        node = self.given.row(PERSON, "~", "rejection", item.subject, item.thing, {})
        self.store.kg_write([replace(node, props={**node.props, "correction": json.dumps(rejection, default=str)})])

    def _take_out(self, item: _Item) -> None:
        """A record goes with its links."""
        for target in self.given.targets(item):
            self.store.kg_delete(item.thing["type"], where=target)

    # --- by a person ---

    def reject(self, record: Union[KgNode, KgEdge], *, by: str, note: Optional[str] = None) -> None:
        item = _named_by_a_person(record, by)
        name = f"{item.thing['type']} {item.named['key']!r}"
        values = self.given.stored(item)
        if values is None:
            raise ValueError(f"{name} is already rejected" if self.given.rejected([item]) else
                             f"no {name} in this workspace")
        cited = values.get("span_id")
        [saved] = self._saved([(item.thing, values, cited)])
        links = [] if item.is_link else [link for link in self._saved(self._links_of(item, cited))
                                         if not link["listed"] or link["values"].keys() - set(link["listed"])]
        self._write(item, {**saved, "links": links, "by": by, "note": note,
                           "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        self._take_out(item)  # last, so an ingest that writes it meanwhile takes it out again (`hold`)

    def _saved(self, stored: Iterable[tuple[dict, dict, Any]]) -> list[dict]:
        """Records or links as they are now, `(thing, values, the passage it cites)`, to put back what no document's list
        says. `listed`: the values one does. `before_lists`: the document it cites, when no list names it and that
        document was ingested before lists were kept, or keeps none."""
        stored = [(_Item(thing, _values(values)), _document_of(cited)) for thing, values, cited in stored]
        givers = self.given.givers(i.subject for i, _document in stored)
        unlisted = self.given.not_listed({document for _i, document in stored} - {None})
        out = []
        for i, document in stored:
            listed = {p for r in givers[i.subject] if r["document_id"] != PERSON
                      for p in ("", *r["properties"])}  # "": the record or link itself
            out.append({"subject": i.subject, "thing": i.thing, "values": i.props, "listed": sorted(listed),
                        "before_lists": document if not listed and document in unlisted else None})
        return out

    def _links_of(self, item: _Item, cited: Any) -> Iterator[tuple[dict, dict, Any]]:
        """The links of a record, as `_saved` takes them; one that cites nothing goes by what the record cites."""
        thing, by_type = item.thing, defaultdict(dict)
        for t in self.given.touching(thing["type"], thing["key_field"], [thing["key"]], _ENGINE_KEYS):
            by_type[t["thing"]["type"]][t["rid"]] = t["thing"]
        for name, things in by_type.items():
            for some in _batches(things):
                for row in self.store.kg_read(name, where={"@rid": some}):
                    yield things[row["@rid"]], row, row.get("span_id") or cited

    def undo(self, record: Union[KgNode, KgEdge], rules: Optional[PackRules] = None) -> bool:
        item = _item(record)
        subject = item.subject
        row = next(iter(self.rows(subject)), None)
        if row is None:
            raise ValueError(f"no rejection of {item.thing['type']} {item.named['key']!r} to undo")
        item, rejection = _Item(row["thing"], {}), row["correction"]
        if blocking := [key for name, _field, key in item.ends if self.rows(_subject(name, key))]:
            raise ValueError(f"{', '.join(map(repr, blocking))} was rejected too: undo that first")
        again = self._again([rejection])
        nodes = [KgNode(i.thing["type"], i.thing["key_field"], {**i.props, i.thing["key_field"]: i.thing["key"]})
                 for i in again if not i.is_link]
        links = self._links_again(item, rejection) if nodes else again
        back = self._put_back(nodes, links, rules)
        self.store.kg_delete(GIVEN_TYPE, where={"given_key": row["given_key"]})  # last: one that stops is run again
        return back

    def _again(self, saved: Iterable[dict]) -> list[_Item]:
        """Those of these records or links that something still gives, with the values they hold now: what the documents
        say, a person's corrections, and what a product's own code gave them."""
        saved = list(saved)
        givers = self.given.givers(s["subject"] for s in saved)
        unlisted = self.given.not_listed({s["before_lists"] for s in saved} - {None})
        out = []
        for s in saved:
            said, corrections = ([r for r in givers[s["subject"]] if (r["document_id"] == PERSON) is person]
                                 for person in (False, True))
            corrected = _latest(corrections, empty=True)
            followed = s["before_lists"] is not None and s["before_lists"] not in unlisted  # its list says it all now
            own = {} if followed else {p: v for p, v in s["values"].items() if p not in s["listed"]}
            if said:
                out.append(_Item(s["thing"], {**own, **_latest(said), **corrected}))
            elif corrections:  # only they keep it, as it would have stayed (`GivenRecords.clean_up`)
                for r in corrections:
                    self.given.update_correction(r, {**r["correction"], "dropped": True})
                out.append(_Item(s["thing"], {**s["values"], "span_id": None, **corrected}))
            elif not s["listed"] and not followed:
                out.append(_Item(s["thing"], own))
        return out

    def _links_again(self, item: _Item, rejection: dict) -> list[_Item]:
        """The links of a record that comes back. One whose other end is rejected too waits for that one."""
        def joins(thing: dict) -> bool:
            return item.subject in {_subject(name, key) for name, _field, key in _Item(thing, {}).ends}

        named = item.subject[1:-1]  # how a link's subject names it
        listed = self.given.rows(where={"kind": ["link", "correction"], "subject": Contains(named, case_sensitive=True)})
        found = {r["subject"]: {"subject": r["subject"], "thing": r["thing"], "values": {}, "listed": [""],
                                "before_lists": None} for r in listed if joins(r["thing"])}
        found.update({link["subject"]: link for link in rejection["links"]})
        rejected = self.given.rejected([_Item(link["thing"], {}) for link in found.values()], lifting=item.subject)
        for link in rejection["links"]:
            if link["subject"] in rejected:
                self._hand_over(link, item.subject)
        return self._again(link for subject, link in found.items() if subject not in rejected)

    def _hand_over(self, link: dict, subject: str) -> None:
        """Save a link with the rejection of its other end."""
        for name, _field, key in _Item(link["thing"], {}).ends:
            for row in self.rows(_subject(name, key)) if _subject(name, key) != subject else ():
                self._write(_Item(row["thing"], {}), {**row["correction"], "links": [*row["correction"]["links"], link]})

    def _put_back(self, nodes: list[KgNode], links: list[_Item], rules: Optional[PackRules]) -> bool:
        """Write what comes back, less a citation of a passage that is gone, a link with an end that is, and what breaks
        a rule. Returns whether the first of them is back."""
        there = self._existing((name, key_field, key) for i in links for name, key_field, key in i.ends)
        there |= {_subject(n.type, n.props[n.key_field]) for n in nodes}
        links = [i for i in links if all(_subject(name, key) in there for name, _field, key in i.ends)]
        cited = {p.get("span_id") for p in (*(n.props for n in nodes), *(i.props for i in links))} - {None}
        passages = self._existing((SPAN_TYPE, "span_id", span) for span in cited)

        def said(props: dict) -> dict:
            return {p: v for p, v in props.items()
                    if v is not None and (p != "span_id" or _subject(SPAN_TYPE, v) in passages)}

        nodes = [replace(n, props=said(n.props)) for n in nodes]
        edges = [KgEdge(**i.thing, props=said(i.props)) for i in links]
        if rules is not None:
            checked = rules.check(nodes, edges, stored=read_stored(self.store, rules, nodes, edges))
            back = len(checked.nodes) == len(nodes) if nodes else bool(checked.edges)
            nodes, edges = checked.nodes, checked.edges
        else:
            back = bool(nodes or edges)
        self.store.kg_write(nodes, edges, ensure_edges=True)
        return back

    def _existing(self, records: Iterable[tuple]) -> set[str]:
        """Those of `records`, `(type, key field, key)`, that are in the graph, by subject."""
        by_type: dict[tuple, set] = defaultdict(set)
        for name, key_field, key in records:
            by_type[name, key_field].add(key)
        return {_subject(name, r[key_field]) for (name, key_field), keys in by_type.items() for some in _batches(keys)
                for r in self.store.kg_read(name, where={key_field: some}, fields=[key_field])}

    def list(self, type: Optional[str] = None, key: Any = None) -> list[Rejection]:
        rows = self.rows()
        givers, found = self.given.givers(r["subject"] for r in rows), []
        for row in rows:
            named, c = _Item(row["thing"], {}).named, row["correction"]
            if type in (None, named["type"]) and (key is None or str(key) == named["key"]):
                documents = {r["document_id"] for r in givers[row["subject"]]} - {PERSON}
                found.append(Rejection(named["type"], named["key"], c["by"], c["at"], c["note"], c["values"],
                                       sorted(documents)))
        return sorted(found, key=lambda r: (r.at, r.type, r.key))

    # --- by an ingest ---

    def leave_out(self, doc_id: str, extractions: list, version: Optional[str]) -> tuple[list, list[dict]]:
        """`extractions` without what a person rejected, and that, as `DocumentReport.rejected`. It goes on `version` of
        the document's list all the same, which says what the document gives."""
        items = _items_of(extractions)
        rejected = self.given.rejected(items.values())
        if not rejected:
            return extractions, []

        def split(x: Any, out: bool) -> Any:
            return x.model_copy(update={kind: [r for r in getattr(x, kind) if (_item(r).subject in rejected) is out]
                                        for kind in ("nodes", "edges")})

        if version is not None:
            self.given.add(doc_id, version, [split(x, True) for x in extractions])
        return [split(x, False) for x in extractions], [{**items[s].named, "reason": why} for s, why in rejected.items()]

    def hold(self, extractions: list) -> None:
        """Take out what was just written and a person rejected since `leave_out` looked."""
        items = _items_of(extractions)
        for subject in self.given.rejected(items.values()):
            self._take_out(items[subject])


def reject_record(ws: Any, record: Union[KgNode, KgEdge], *, by: str, note: Optional[str] = None) -> None:
    """Take out a stored record, with its links, or one link, because a person says it is wrong, and remember who and
    when. `record` names it (its key, or a `KgEdge`'s ends); its values are not read. No later ingest brings it back:
    `DocumentReport.rejected` lists it each time a document gives it. To move a link, reject the wrong one and write the
    right one with `kg_write`. `by`: who, as your product names people. Raises `ValueError`, and changes nothing, for a
    record that is not there and for a type the engine writes itself (`Document`)."""
    Rejections(ws._store).reject(record, by=by, note=note)


def rejections(ws: Any, type: Optional[str] = None, key: Any = None) -> list[Rejection]:
    """The records and links people rejected, oldest first; of one `type`, and of one `key` (`from -> to` for a link)."""
    return Rejections(ws._store).list(type, key)


def undo_rejection(ws: Any, record: Union[KgNode, KgEdge]) -> bool:
    """Take a rejection back. The record returns with its links as the documents give them now, with the values people
    corrected and your own code wrote. Returns whether it is back: it is not when no document gives it any more, or when
    it breaks an `sh:Violation` rule of the pack; a later ingest may still bring it. Raises `ValueError` when it was not
    rejected, and for a link when one of the records it joins is still rejected."""
    rules = None if ws._config.pack is None else load_pack_rules(ws._config.pack)
    return Rejections(ws._store).undo(record, rules)
