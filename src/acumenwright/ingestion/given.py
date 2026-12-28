"""What each document gave the graph, and removing what its new version no longer gives (ADR-0171).

Every reading of a document has a version, and lists the records and links it gives before they are written. When a run
ends, what only an earlier version of a document gave is removed. A record several documents give is on each one's list,
so none of them removes what another still says."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field, replace
from typing import Any, Collection, Iterable, Iterator, Mapping, Optional, Union

from acumenwright.ontology.pack_schema import load_kg_schema
from acumenwright.ontology.rules import Stored
from acumenwright.store.arcadedb import (ATTACHED_TO_EDGE_TYPE, CHUNK_TYPE, DELTA_TYPE, DOCUMENT_TYPE,
                                       EMBEDDED_IN_EDGE_TYPE, ENTITY_TYPE, FLAG_TYPE, GIVEN_TYPE, REL_EDGE_TYPE, SPAN_TYPE)
from acumenwright.store.seam import Contains, KgEdge, KgNode, Range

_BATCH = 500  # keys per query
_BEFORE = "0"  # sorts before every version: what a document gave before the engine kept lists
PERSON = "!person"  # in place of a document id, and sorts before every one: what a person corrected (`corrections.py`)
_REMOVED = "~"  # sorts after every version: the document is gone, so every version of it is an earlier one
_ENGINE_TYPES = {ATTACHED_TO_EDGE_TYPE, CHUNK_TYPE, DELTA_TYPE, DOCUMENT_TYPE, EMBEDDED_IN_EDGE_TYPE, ENTITY_TYPE,
                 FLAG_TYPE, GIVEN_TYPE, REL_EDGE_TYPE, SPAN_TYPE}  # on no document's list
_LINK_FIELDS = ("type", "from_type", "from_key_field", "from_key", "to_type", "to_key_field", "to_key")

ANOTHER_DOCUMENT = "another document also gave it"
LINKED_FROM_ANOTHER = "a record another document gave is linked to it"
CORRECTED = "a person corrected it"
FOR_A_CORRECTED = "it belongs to a record a person corrected"
REJECTED = "a person rejected it"
FOR_A_REJECTED = "it is a link of a record a person rejected"
CHANGED_SINCE = "its value was changed after the document was read"
PASSAGE_REMOVED = "it cites a passage that was removed"
LINK_REMOVED = "a record it was linked to was removed"
NEWER = "a newer reading of the document has started"
BEFORE_THE_LIST = "it was there before the engine listed what each document gives, so who gave it is not known"


@dataclass
class Reading:
    """What the end of a run needs of one document that was written: its version (None = nothing is listed or removed),
    its passages and embedded files, why the reading is `incomplete`, whether the extractor `gave` anything, and the
    `refused` records (`UnitExtraction`s, as built-in values)."""

    doc_id: str
    version: Optional[str] = None
    passages: list[str] = field(default_factory=list)
    embedded: list[str] = field(default_factory=list)
    embedded_skipped: bool = False
    incomplete: Optional[str] = None
    gave: bool = True
    refused: list = field(default_factory=list)


@dataclass
class CleanUp:
    """What cleaning up after one document did: see the `DocumentReport` fields of the same names. `now`: the passages
    it has now. `moved`: the new id of each removed passage whose text is still there. `lost_text`: the text of the
    removed ones. `whole`: the document itself was removed."""

    removed: list[dict] = field(default_factory=list)
    kept: list[dict] = field(default_factory=list)
    passages: list[str] = field(default_factory=list)
    now: set[str] = field(default_factory=set)
    moved: dict[str, str] = field(default_factory=dict)
    lost_text: str = ""
    whole: bool = False


@dataclass
class _Item:
    """One record or link on a document's list, with the values it was given."""

    thing: dict  # `{type, key_field, key}`, or `_LINK_FIELDS`
    props: dict
    unsure: set = field(default_factory=set)  # the values only the graph itself says it gave (`_BEFORE`)

    @property
    def is_link(self) -> bool:
        return "from_key" in self.thing

    @property
    def named(self) -> dict:
        """As the report names it, and as a `RuleBreach` does."""
        t = self.thing
        return {"type": t["type"], "key": f"{t['from_key']} -> {t['to_key']}" if self.is_link else str(t["key"])}

    @property
    def subject(self) -> str:
        return _thing_subject(self.thing) if self.is_link else _subject(self.thing["type"], self.thing["key"])

    @property
    def ends(self) -> list[tuple]:
        """The records a link joins, `(type, key field, key)`; none for a record."""
        return [tuple(self.thing[f"{end}_{f}"] for f in ("type", "key_field", "key"))
                for end in (("from", "to") if self.is_link else ())]


def _item(record: Union[KgNode, KgEdge]) -> _Item:
    if isinstance(record, KgEdge):
        return _Item({f: getattr(record, f) for f in _LINK_FIELDS}, dict(record.props))
    values = {p: v for p, v in record.props.items() if p != record.key_field}
    return _Item({"type": record.type, "key_field": record.key_field, "key": record.props.get(record.key_field)}, values)


def _items_of(extractions: Iterable[Any]) -> dict[str, _Item]:
    """The records and links of `extractions`, by subject."""
    items = [_item(record) for x in extractions for record in (*x.nodes, *x.edges)]
    return {i.subject: i for i in items}


def _named_by_a_person(record: Union[KgNode, KgEdge], by: str) -> _Item:
    """The record or link a person corrects or rejects, `by` whom."""
    item = _item(record)
    if not by.strip():
        raise ValueError("say who says so: `by` is empty")
    if item.thing["type"] in _ENGINE_TYPES:
        raise ValueError(f"the engine writes {item.thing['type']} itself; only what an extractor gives can be corrected "
                         "or rejected")
    return item


def _subject(*parts: Any) -> str:
    """The same text for the same record or link, whichever document gives it."""
    return json.dumps([str(p) for p in parts], ensure_ascii=False)


def _link_subject(e: KgEdge) -> str:
    return _thing_subject({f: getattr(e, f) for f in _LINK_FIELDS})


def _thing_subject(link: dict) -> str:
    return _subject(*(link[f] for f in ("type", "from_type", "from_key", "to_type", "to_key")))


def _link_thing(name: str, start: tuple, end: tuple) -> dict:
    """A link as a list holds it; each end is `(type, key field, key)`."""
    return dict(zip(_LINK_FIELDS, (name, *start, *end)))


def _batches(keys: Iterable) -> Iterator[list]:
    keys = sorted(set(keys), key=str)
    return (keys[i:i + _BATCH] for i in range(0, len(keys), _BATCH))


class GivenRecords:
    """The lists of one workspace's store."""

    def __init__(self, store: Any) -> None:
        self.store = store

    # --- writing a list ---

    def open(self, doc_id: str) -> str:
        """Start a new version of the document's list, before anything of it is stored. Versions sort by time. A
        document that is in the graph with no list is marked, for its first complete reading to clean up (`_adopt`)."""
        version = f"{time.time_ns():020d}-{uuid.uuid4().hex[:8]}"
        versions = [version] if self._is_listed(doc_id) or not self._has_passages(doc_id) else [version, _BEFORE]
        self.store.kg_write([self.row(doc_id, v, "document", _subject(DOCUMENT_TYPE, doc_id), {}, {})
                             for v in versions])
        return version

    def add(self, doc_id: str, version: str, extractions: Iterable[Any]) -> None:
        """List what `extractions` give, before it is written: a write that fails leaves an entry with no record, never
        a record on no list."""
        items: dict[str, _Item] = {}
        for extraction in extractions:
            for n in extraction.nodes:
                key = n.props.get(n.key_field)
                thing = {"type": n.type, "key_field": n.key_field, "key": key}
                items.setdefault(_subject(n.type, key), _Item(thing, {})).props.update(n.props)
            for e in extraction.edges:
                thing = {f: getattr(e, f) for f in _LINK_FIELDS}
                items.setdefault(_link_subject(e), _Item(thing, {})).props.update(e.props)
        self._write_items(doc_id, version, items)

    def _write_items(self, doc_id: str, version: str, items: Mapping[str, _Item]) -> None:
        self.store.kg_write([self.row(doc_id, version, "link" if i.is_link else "record", subject, i.thing, i.props)
                             for subject, i in items.items()])

    @staticmethod
    def row(doc_id: str, version: str, kind: str, subject: str, thing: dict, props: dict) -> KgNode:
        given_key = hashlib.sha256("\n".join((doc_id, version, subject)).encode()).hexdigest()
        return KgNode(GIVEN_TYPE, "given_key", {
            "given_key": given_key, "document_id": doc_id, "version": version, "kind": kind, "subject": subject,
            "thing": json.dumps(thing, ensure_ascii=False, default=str),
            "properties": json.dumps(props, ensure_ascii=False, default=str)})

    # --- reading the lists ---

    def rows(self, **selection: Any) -> list[dict]:
        rows = self.store.kg_read(GIVEN_TYPE, fields=["given_key", "document_id", "version", "kind", "subject", "thing",
                                                      "properties", "correction"], **selection)
        return [{**r, "thing": json.loads(r["thing"]), "properties": json.loads(r["properties"]),
                 "correction": json.loads(r.get("correction") or "null")} for r in rows]

    def givers(self, subjects: Iterable[str]) -> dict[str, list[dict]]:
        """Every list entry for each of `subjects`, whichever document and version it is of; what a person corrected is
        one, what a person rejected is not."""
        found: dict[str, list[dict]] = defaultdict(list)
        for some in _batches(subjects):
            for row in self.rows(where={"subject": some}):
                if row["kind"] != "rejection":
                    found[row["subject"]].append(row)
        return found

    def rejected(self, items: Iterable[_Item], lifting: Optional[str] = None) -> dict[str, str]:
        """Those of `items` that a person rejected, or an end of which a person did, by subject, each with that reason.
        `lifting`: a subject not to count. Usually there are none, for the price of one read; a product may run the
        write stage with its own writer and no store."""
        where = {"document_id": PERSON, "kind": "rejection"}
        if self.store is None or not self.store.kg_read(GIVEN_TYPE, where=where, fields=["given_key"], limit=1):
            return {}
        ends = {i.subject: {_subject(name, key) for name, _field, key in i.ends} for i in items}
        found = {r["subject"] for some in _batches({*ends, *(e for both in ends.values() for e in both)})
                 for r in self.store.kg_read(GIVEN_TYPE, where={**where, "subject": some}, fields=["subject"])} - {lifting}
        return {s: REJECTED if s in found else FOR_A_REJECTED for s, both in ends.items() if s in found or both & found}

    def stored(self, item: _Item) -> Optional[dict]:
        """The values the graph holds of the record or link; None when it is not there."""
        for target in self.targets(item):
            for row in self.store.kg_read(item.thing["type"], where=target):
                return {p: v for p, v in row.items() if not p.startswith("@")}
        return None

    def _is_listed(self, doc_id: str) -> bool:
        return bool(self.store.kg_read(GIVEN_TYPE, where={"document_id": doc_id, "kind": "document"},
                                       fields=["given_key"], limit=1))

    def _has_passages(self, doc_id: str) -> bool:
        return bool(self.store.kg_read(SPAN_TYPE, where={"document_id": doc_id}, fields=["span_id"], limit=1))

    def _earlier(self, reading: Reading) -> list[dict]:
        return self.rows(where={"document_id": reading.doc_id}, key_range=("version", "", reading.version))

    def not_listed(self, documents: Iterable[str]) -> set[str]:
        """Those whose lists do not say all they gave, since they were first ingested before lists were kept."""
        documents, versions = set(documents), defaultdict(set)
        for some in _batches(documents):
            for r in self.rows(where={"document_id": some, "kind": "document"}):
                versions[r["document_id"]].add(r["version"])
        return {d for d in documents if not versions[d] or _BEFORE in versions[d]}

    # --- a document from before the lists ---

    def _adopt(self, doc_id: str, replaced: Mapping[str, str], types: Optional[Collection[str]] = None) -> None:
        """List what the graph says a document gave before lists were kept. `types`: what ingestion writes; None = the
        types on any list, so what a product's own step wrote is not taken for the document's."""
        found = self._from_citations(doc_id, replaced)
        if types is None:
            types = self._listed_types({i.thing["type"] for i in found.values()})
        self._write_items(doc_id, _BEFORE, {s: i for s, i in found.items() if i.thing["type"] in types})

    def _listed_types(self, types: Iterable[str]) -> set[str]:
        def is_listed(name: str) -> bool:
            start = _subject(name)[:-1] + ", "  # how each subject of this type starts
            return bool(self.store.kg_read(GIVEN_TYPE, where={"document_id": Range(gt=PERSON)},
                                           key_range=("subject", start, start + "\uffff"),
                                           fields=["given_key"], limit=1))
        return {name for name in types if is_listed(name)}

    def _from_citations(self, doc_id: str, replaced: Mapping[str, str]) -> dict[str, _Item]:
        """The records that cite the document, and the links that do or that cite nothing and are on such a record. A
        link that cites nothing is left out when its other end cites a document with no list: it may be that one's."""
        first, last = f"{doc_id}:", f"{doc_id};"  # every span id that starts `<document>:`
        key_fields, items, links = self._key_fields(), {}, []
        for name, key_field in key_fields.items():
            records = self.store.kg_read(name, key_range=("span_id", first, last))
            for r in records:
                thing = {"type": name, "key_field": key_field, "key": r[key_field]}
                items[_subject(name, r[key_field])] = _Item(thing, _values(r))
            for some in _batches(r[key_field] for r in records):
                links += self.touching(name, key_field, some)
        links += self._cited_links(Range(ge=first, lt=last))
        unlisted = self._unlisted((link["far_span"] for link in links if not link["span"]), doc_id, replaced)
        for link in links:
            cited = _document_of(link["span"])
            if cited == doc_id or (cited is None and _document_of(link["far_span"]) not in unlisted):
                items[link["link"]] = _Item(link["thing"], {"span_id": link["span"]} if link["span"] else {})
        return items

    # --- the rule check ---

    def without_replaced(self, stored: Stored, replaced: Mapping[str, str], extractions: Iterable[Any]) -> Stored:
        """`stored` as it will be once the earlier versions in `replaced` (document -> its new version) are cleaned up,
        so no rule counts a value on its way out. `extractions` are the records being checked."""
        giving = {_subject(n.type, n.props.get(n.key_field)) for x in extractions for n in x.nodes}
        giving |= {_link_subject(e) for x in extractions for e in x.edges}
        records = {_subject(*key): (key, props) for key, props in stored.records.items()}
        links = {_link_subject(link): link for link in stored.links}
        givers = self.givers([*records, *links])

        def left(subject: str, props: dict) -> Optional[dict]:
            live = [r for r in givers[subject] if not _is_replaced(r, replaced)]
            going = [r for r in givers[subject] if _is_replaced(r, replaced)]
            if not going:
                return props
            if not live and subject not in giving:
                return None
            old, says = _joined(going), _latest(live)
            out = dict(props)
            for p in old.props.keys() & props.keys():
                if p in says:
                    out[p] = says[p] if _same(props[p], old.props[p]) else props[p]
                elif p not in old.unsure:
                    del out[p]
            return out

        out = Stored()
        for subject, (key, props) in records.items():
            if (props := left(subject, props)) is not None:
                out.records[key] = props
        for subject, link in links.items():
            if (props := left(subject, link.props)) is not None:
                out.links.append(replace(link, props=props))
        return out

    def given_by_another(self, doc_id: str, subjects: Iterable[tuple]) -> dict[tuple, str]:
        """Those of `subjects` (`(type, key)`, or a link's type and ends) that another document gave or a person
        corrected, each with that reason."""
        by_text = {_subject(*s): s for s in subjects}
        others = {text: {r["document_id"] for r in rows} - {doc_id} for text, rows in self.givers(by_text).items()}
        return {by_text[text]: CORRECTED if PERSON in who else ANOTHER_DOCUMENT for text, who in others.items() if who}

    # --- cleaning up ---

    def replaces(self, reading: Reading, replaced: Mapping[str, str]) -> tuple[bool, Optional[str]]:
        """Whether this reading replaces the document's earlier versions; and if not, why, when there is anything
        earlier to remove. `replaced`: the documents of this run found so far whose earlier versions are replaced."""
        if reading.version is None:
            return False, None
        if self._has_newer(reading):
            return False, NEWER
        earlier = self._earlier(reading)
        why = reading.incomplete
        if why is None and any(r["kind"] == "document" and r["version"] == _BEFORE for r in earlier):
            self._adopt(reading.doc_id, replaced)
            earlier = self._earlier(reading)
        old_records = any(r["kind"] != "document" for r in earlier)
        old_passages = self._old_passages(reading)
        if why is None and old_passages and not reading.passages:
            why = "the new version has no text"
        if why is None and old_records and not reading.gave:
            why = "no record was extracted from the new version"
        if why is None:
            return True, None
        return False, why if old_records or old_passages or self._old_embedded(reading) else None

    def _has_newer(self, reading: Reading) -> bool:
        return any(r["version"] > reading.version
                   for r in self.rows(where={"document_id": reading.doc_id, "kind": "document"}))

    def _old_passages(self, reading: Reading) -> list[str]:
        now = set(reading.passages)
        return [r["span_id"] for r in self.store.kg_read(SPAN_TYPE, where={"document_id": reading.doc_id},
                                                         fields=["span_id"]) if r["span_id"] not in now]

    def _follow_moved(self, reading: Reading, done: CleanUp) -> None:
        """Find the removed passages that only moved, the same text under a new id, and keep the ontology terms accepted
        on them."""
        if not done.passages or not reading.passages:
            return
        going, terms, places, lost = set(done.passages), defaultdict(set), defaultdict(list), []
        for r in self.store.kg_read(SPAN_TYPE, where={"document_id": reading.doc_id},
                                    fields=["span_id", "text", "terms"]):
            has = json.loads(r.get("terms") or "[]")
            if r["span_id"] in going:
                terms[r["text"]].update(has)
                lost.append((r["span_id"], r["text"]))
            else:
                places[r["text"]].append((r["span_id"], set(has)))
        done.moved = {span_id: places[text][0][0] for span_id, text in lost if places[text]}
        done.lost_text = "\n".join(text for _span_id, text in lost)
        for text, wanted in terms.items():
            for span_id, has in places[text]:
                if wanted - has:
                    self.store.kg_update(SPAN_TYPE, set={"terms": json.dumps(sorted(wanted | has))},
                                         where={"span_id": span_id})

    def _old_embedded(self, reading: Reading) -> list[str]:
        now = set(reading.embedded)
        return [r["doc_id"] for r in self.store.kg_read(DOCUMENT_TYPE, where={"parent_doc_id": reading.doc_id},
                                                        fields=["doc_id"]) if r["doc_id"] not in now]

    def _with_embedded(self, reading: Reading) -> list[Reading]:
        """The files embedded in the document that `reading` does not hold, and those inside them, to be removed whole."""
        gone: list[Reading] = []
        waiting = self._old_embedded(reading)
        while waiting:
            gone.append(Reading(waiting.pop(), _REMOVED))
            waiting += self._old_embedded(gone[-1])
        return gone

    def taken_out(self, reading: Reading) -> tuple[list[Reading], list[dict]]:
        """The embedded files the document no longer holds, and those inside them, each to be removed whole; and those
        that stay, as `DocumentReport.kept`."""
        if reading.embedded_skipped:
            why = "an embedded file of the new version could not be read, and may be this one"
            return [], [{"type": DOCUMENT_TYPE, "key": doc_id, "reason": why} for doc_id in self._old_embedded(reading)]
        gone = self._with_embedded(reading)
        removing = {one.doc_id: _REMOVED for one in gone}
        for doc_id in self.not_listed(removing):
            self._adopt(doc_id, removing)
        return gone, []

    def whole(self, doc_id: str, types: Optional[Collection[str]] = None) -> list[Reading]:
        """The document and the files embedded in it, innermost first, each to be removed whole. `types`: the record and
        link types ingestion writes, which only a document from before the lists needs. Changes nothing when it raises."""
        traces = ((SPAN_TYPE, {"document_id": doc_id}), (GIVEN_TYPE, {"document_id": doc_id}),
                  (DOCUMENT_TYPE, {"doc_id": doc_id}),  # and, when an earlier removal stopped there, the review queue
                  (FLAG_TYPE, {"status": "pending", "flag": Contains(json.dumps(doc_id), case_sensitive=True)}))
        if not any(self.store.kg_read(name, where=where, limit=1, fields=["@rid"]) for name, where in traces):
            raise ValueError(f"no document {doc_id!r} in this workspace")
        reading = Reading(doc_id, _REMOVED)
        readings = [reading, *self._with_embedded(reading)]
        removing = {r.doc_id: _REMOVED for r in readings}
        adopting = self.not_listed(removing)
        if types is None:
            cited = {i.thing["type"] for d in adopting for i in self._from_citations(d, removing).values()}
            if unknown := sorted(cited - self._listed_types(cited)):
                raise ValueError(
                    f"{doc_id!r} was ingested before the engine listed what each document gives, and no list says "
                    f"whether ingestion or your own code wrote these: {', '.join(unknown)}. Pass record_types with the "
                    "types your ingestion writes; records of the others stay and are reported")
        for d in adopting:
            self._adopt(d, removing, types)
        return readings[::-1]

    def clean_up(self, reading: Reading, replaced: Mapping[str, str]) -> CleanUp:
        """Remove what only earlier versions of the document gave. `replaced` holds every document whose earlier
        versions this run replaces, so one document's old list does not keep what another's drops."""
        if self._has_newer(reading):  # it may have started since `replaces`, and its passages are not known here
            raise RuntimeError(NEWER)
        done = CleanUp(now=set(reading.passages), whole=reading.version == _REMOVED)
        rows = self._earlier(reading)
        by_subject: dict[str, list[dict]] = defaultdict(list)
        for r in rows:
            if r["kind"] != "document":
                by_subject[r["subject"]].append(r)
        givers = self.givers(by_subject)
        gone: dict[str, _Item] = {}
        corrected: set[str] = set()  # what only its correction keeps
        items = {subject: _joined(old) for subject, old in by_subject.items()}
        rejected = self.rejected(items.values())  # out of the graph already
        for subject, item in items.items():
            if subject in rejected:
                continue
            live = [r for r in givers[subject] if not _is_replaced(r, replaced)]
            if any(r["document_id"] != PERSON for r in live):
                self._settle_values(item, live, reading.doc_id, done)
            elif live:
                self._keep_corrected(item, live, done)
                corrected.add(subject)
            else:
                gone[subject] = item
        staying = {s for s, i in gone.items() if corrected & {_subject(name, key) for name, _field, key in i.ends}}
        done.kept += [{**gone.pop(s).named, "reason": FOR_A_CORRECTED} for s in sorted(staying)]
        self.remove_links([i for i in gone.values() if i.is_link], reading.doc_id, replaced, done)
        held = corrected | staying | self.remove_records({s: i for s, i in gone.items() if not i.is_link},
                                                         reading.doc_id, replaced, done, staying)
        done.passages = self._old_passages(reading)
        self._follow_moved(reading, done)
        for some in _batches(done.passages):
            self.store.kg_delete(SPAN_TYPE, where={"span_id": some})
        if done.whole:
            self.store.kg_delete(DOCUMENT_TYPE, where={"doc_id": reading.doc_id})
            done.removed.append({"type": DOCUMENT_TYPE, "key": reading.doc_id})
        # last, so a run that stops here does it all again; what is held stays listed, for the next reading to try
        for some in _batches(r["given_key"] for r in rows if r["subject"] not in held):
            self.store.kg_delete(GIVEN_TYPE, where={"given_key": some})
        return done

    def _keep_corrected(self, item: _Item, corrections: list[dict], done: CleanUp) -> None:
        """A record or link no document gives any more and a person corrected: it stays as it is, without its citation."""
        if cited := item.props.get("span_id"):
            self._set_values(item, {"span_id": (cited, None)})
        for row in corrections:
            self.update_correction(row, {**row["correction"], "dropped": True})  # undoing it needs to know
        done.kept.append({**item.named, "properties": sorted(_latest(corrections, empty=True)), "reason": CORRECTED})

    def update_correction(self, row: dict, correction: dict) -> bool:
        """Note something on a correction. False when a person changed it since `row` was read, and nothing is noted."""
        before, after = (json.dumps(c, default=str) for c in (row["correction"], correction))
        return before == after or bool(self.store.kg_update(GIVEN_TYPE, set={"correction": after}, where={
            "given_key": row["given_key"], "correction": before}))

    def _settle_values(self, item: _Item, live: list[dict], doc_id: str, done: CleanUp) -> None:
        """A record or link that stays: each value (its citation is one) that only the document's earlier versions gave
        goes back to what the other documents say, or is taken off when none says anything."""
        given_now = {p for r in live if r["document_id"] == doc_id for p in r["properties"]}
        others = [r for r in live if r["document_id"] != doc_id]
        says = _latest(others)
        old = {p: v for p, v in item.props.items() if v is not None and p not in given_now}
        back, _ = self._set_values(item, {p: (v, says[p]) for p, v in old.items()
                                          if p in says and not _same(says[p], v)})
        cleared, changed = self._set_values(item, {p: (v, None) for p, v in old.items()
                                                   if p not in says and p not in item.unsure})
        if cleared:
            done.removed.append({**item.named, "properties": sorted(cleared)})
        if changed:
            done.kept.append({**item.named, "properties": sorted(changed), "reason": CHANGED_SINCE})
        if unsure := sorted(p for p in old if p not in says and p in item.unsure):
            done.kept.append({**item.named, "properties": unsure, "reason": BEFORE_THE_LIST})
        back -= {"span_id"}
        documents = [r for r in others if r["document_id"] != PERSON]
        if documents and (back or len(others) == len(live)):
            document = _document_of(says.get("span_id")) or max(documents, key=_version)["document_id"]
            done.kept.append({**item.named, "reason": ANOTHER_DOCUMENT, "document": document,
                              **({"properties": sorted(back)} if back else {})})

    def _set_values(self, item: _Item, values: dict[str, tuple[Any, Any]]) -> tuple[set[str], set[str]]:
        """Replace values, `{property: (the document's value, the new one)}`, unless something changed them since.
        Returns those replaced and those changed since."""
        taken, changed = set(), set()
        if not values:
            return taken, changed
        name = item.thing["type"]
        for target in self.targets(item):
            for row in self.store.kg_read(name, where=target, fields=list(values)):
                ours = {p: new for p, (value, new) in values.items()
                        if row.get(p) is not None and row[p] in (value, json.dumps(value))}
                if ours:
                    self.store.kg_update(name, set=ours, where=target)
                    taken.update(ours)
                for p, (value, new) in values.items():
                    if p in ours or row.get(p) is None:
                        continue
                    # the database stored it by its declared type, so it may be the same value to it and not to us
                    if not isinstance(value, (list, dict)) and self.store.kg_update(
                            name, set={p: new}, where={**target, p: value}):
                        taken.add(p)
                    else:
                        changed.add(p)
        return taken, changed

    def targets(self, item: _Item) -> list[dict]:
        """The `where` that finds the stored record, or each stored link."""
        if item.is_link:
            return [{"@rid": link["rid"]} for link in self._stored_links([item])]
        return [{item.thing["key_field"]: item.thing["key"]}]

    def _stored_links(self, items: Iterable[_Item]) -> Iterator[dict]:
        """The stored links of `items`: `{rid, span, item}`."""
        by_ends: dict[tuple, dict[tuple, _Item]] = defaultdict(dict)
        for i in items:
            t = i.thing
            by_ends[t["type"], t["from_type"], t["from_key_field"], t["to_type"], t["to_key_field"]][
                str(t["from_key"]), str(t["to_key"])] = i
        for (name, from_type, from_field, to_type, to_field), wanted in by_ends.items():
            for some in _batches(i.thing["from_key"] for i in wanted.values()):
                starts = {str(k) for k in some}
                ends = sorted({i.thing["to_key"] for (start, _), i in wanted.items() if start in starts}, key=str)
                for row in self.store.kg_edges(
                        from_type, where={from_field: some}, edge_type=name, target_where={to_field: ends},
                        select={"rid": "e.@rid", "span": "e.span_id", "from_key": f"c.{from_field}",
                                "to_key": f"v.{to_field}", "to_type": "v.@type"}):
                    item = wanted.get((str(row["from_key"]), str(row["to_key"])))
                    if item is not None and row["to_type"] == to_type:
                        yield {"rid": row["rid"], "span": row["span"], "item": item}

    def remove_links(self, items: list[_Item], doc_id: str, replaced: Mapping[str, str], done: CleanUp) -> None:
        going: dict[str, _Item] = {}
        links = list(self._stored_links(items))
        unlisted = self._unlisted((link["span"] for link in links), doc_id, replaced)
        for link in links:
            if _document_of(link["span"]) in unlisted:
                done.kept.append({**link["item"].named, "reason": ANOTHER_DOCUMENT})
            else:
                going[link["rid"]] = link["item"]
        for name in {i.thing["type"] for i in going.values()}:
            for some in _batches(rid for rid, i in going.items() if i.thing["type"] == name):
                self.store.kg_delete(name, where={"@rid": some})
        done.removed += _unique(i.named for i in going.values())

    def remove_records(self, items: dict[str, _Item], doc_id: str, replaced: Mapping[str, str], done: CleanUp,
                       staying: Collection[str] = ()) -> set[str]:
        """Remove the records with the links left on them, unless one is in `staying`. Returns those that stay because
        a record that stays is linked to them."""
        held: set[str] = set()
        by_type: dict[tuple, dict[str, str]] = defaultdict(dict)  # (type, key field) -> key as text -> subject
        for subject, i in items.items():
            by_type[i.thing["type"], i.thing["key_field"]][str(i.thing["key"])] = subject
        for (name, key_field), subjects in by_type.items():
            for some in _batches(items[s].thing["key"] for s in subjects.values()):
                stored = {str(r[key_field]): r for r in self.store.kg_read(name, where={key_field: some},
                                                                           fields=[key_field, "span_id"])}
                unlisted = self._unlisted((r.get("span_id") for r in stored.values()), doc_id, replaced)
                cited = {key for key, r in stored.items() if _document_of(r.get("span_id")) in unlisted}
                going = {key: r[key_field] for key, r in stored.items() if key not in cited}
                linked, cut = self._links_left(name, key_field, going, doc_id, replaced, staying)
                done.kept += [{"type": name, "key": key, "reason": reason}
                              for key, reason in sorted({**dict.fromkeys(cited, ANOTHER_DOCUMENT), **linked}.items())]
                held |= {subjects[key] for key in linked}
                done.kept += _unique({**record, "reason": LINK_REMOVED} for key, record in cut if key not in linked)
                going = {key: value for key, value in going.items() if key not in linked}
                self.store.kg_delete(name, where={key_field: list(going.values())})
                done.removed += [{"type": name, "key": key} for key in going]
        return held

    def _links_left(self, name: str, key_field: str, going: dict[str, Any], doc_id: str,
                    replaced: Mapping[str, str], staying: Collection[str]) -> tuple[dict[str, str], list[tuple[str, dict]]]:
        """What the links still on these records say: which of the records must stay for a link, with the reason, and
        the records no document gave (a product's own step wrote them) that would lose a link, `(key, record)`."""
        touching = self.touching(name, key_field, list(going.values()))
        givers = self.givers({s for t in touching for s in (t["link"], t["far"])})
        unlisted = self._unlisted((span for t in touching for span in (t["span"], t["far_span"])), doc_id, replaced)
        linked, cut = {}, []
        for t in touching:
            others = [r["document_id"] for s in (t["link"], t["far"]) for r in givers[s]
                      if r["document_id"] != doc_id and not _is_replaced(r, replaced)]
            if t["link"] in staying or PERSON in others:
                linked[t["key"]] = FOR_A_CORRECTED
                continue
            if givers[t["link"]] and all(_is_replaced(r, replaced) for r in givers[t["link"]]):
                continue  # the link goes in this run as well
            if others or unlisted & {_document_of(t["span"]), _document_of(t["far_span"])}:
                linked.setdefault(t["key"], LINKED_FROM_ANOTHER)
            elif not givers[t["far"]]:
                cut.append((t["key"], t["far_named"]))
        return linked, cut

    def _unlisted(self, cited: Iterable[Any], doc_id: str, replaced: Mapping[str, str]) -> set[str]:
        """The other documents among those cited that a citation alone says gave something (`not_listed`)."""
        return self.not_listed({d for d in map(_document_of, cited) if d and d != doc_id and d not in replaced})

    def _key_fields(self) -> dict[str, str]:
        return {v.name: v.unique_index for pack in self.store.schema_packs() for v in load_kg_schema(pack)[0]
                if v.unique_index}

    def touching(self, name: str, key_field: str, keys: list, engine: Mapping[str, str] = {}) -> list[dict]:
        """The links on these records to the pack's own records, and to the `engine`'s of these types (type -> key
        field): `{key, rid, link, span, thing, far, far_named, far_span}`."""
        out: list[dict] = []
        if not keys:
            return out
        key_fields = {**self._key_fields(), **engine}
        far = {f"far_{f}": f"v.{f}" for f in set(key_fields.values()) | {"span_id"}}
        for direction in ("out", "in"):
            for row in self.store.kg_edges(name, where={key_field: keys}, direction=direction,
                                           select={"key": f"c.{key_field}", "rid": "e.@rid", "link": "e.@type",
                                                   "span": "e.span_id", "far_type": "v.@type", **far}):
                far_type = row["far_type"]
                if far_type not in key_fields:
                    continue  # an engine record (a passage, a document)
                near, end = (name, key_field, row["key"]), (far_type, key_fields[far_type],
                                                            row[f"far_{key_fields[far_type]}"])
                thing = _link_thing(row["link"], *((near, end) if direction == "out" else (end, near)))
                out.append({"key": str(row["key"]), "rid": row["rid"], "link": _thing_subject(thing),
                            "span": row["span"], "thing": thing,
                            "far": _subject(end[0], end[2]), "far_named": {"type": far_type, "key": str(end[2])},
                            "far_span": row["far_span_id"]})
        return out

    def _cited_links(self, spans: Any) -> list[dict]:
        """The links between the pack's records that cite `spans` (a list or a `Range`): `{link, span, thing, far_span}`."""
        out, key_fields = [], self._key_fields()
        ends = {f"{side}_{f}": f"{side}V().{f}" for side in ("out", "in") for f in set(key_fields.values())}
        for name in sorted({e for pack in self.store.schema_packs() for e in load_kg_schema(pack)[1]}):
            for row in self.store.kg_edges(edge_type=name, edge_where={"span_id": spans}, select={
                    "span": "span_id", "out_type": "outV().@type", "in_type": "inV().@type", **ends}):
                if row["out_type"] in key_fields and row["in_type"] in key_fields:
                    start, end = ((row[f"{side}_type"], key_fields[row[f"{side}_type"]],
                                   row[f"{side}_{key_fields[row[f'{side}_type']]}"]) for side in ("out", "in"))
                    thing = _link_thing(name, start, end)
                    out.append({"link": _thing_subject(thing), "span": row["span"], "thing": thing, "far_span": None})
        return out

    def citing(self, passages: Iterable[str]) -> list[tuple[str, dict]]:
        """What still cites these removed passages: `(passage, DocumentReport.kept entry)`."""
        passages = list(passages)
        if not passages:
            return []
        key_fields = self._key_fields()
        found: list[tuple[str, dict]] = []
        chunk_of = {p.rsplit("#", 1)[0]: p for p in passages}  # the entity graph cites the chunk a passage is in
        for some in _batches(chunk_of):
            still = {r["parent_chunk_id"] for r in self.store.kg_read(SPAN_TYPE, where={"parent_chunk_id": some},
                                                                      fields=["parent_chunk_id"])}
            some = [c for c in some if c not in still]
            for row in self.store.kg_read(ENTITY_TYPE, where={"chunk_id": some}, fields=["entity_id", "chunk_id"]):
                found.append((chunk_of[row["chunk_id"]],
                              {"type": ENTITY_TYPE, "key": row["entity_id"], "reason": PASSAGE_REMOVED}))
            for row in self.store.kg_edges(edge_type=REL_EDGE_TYPE, edge_where={"chunk_id": some}, select={
                    "chunk": "chunk_id", "from_key": "outV().entity_id", "to_key": "inV().entity_id"}):
                found.append((chunk_of[row["chunk"]], {"type": REL_EDGE_TYPE, "reason": PASSAGE_REMOVED,
                                                       "key": f"{row['from_key']} -> {row['to_key']}"}))
        for some in _batches(passages):
            for name, key_field in key_fields.items():
                for row in self.store.kg_read(name, where={"span_id": some}, fields=[key_field, "span_id"]):
                    found.append((row["span_id"], {"type": name, "key": str(row[key_field]), "reason": PASSAGE_REMOVED}))
            for link in self._cited_links(some):
                found.append((link["span"], {**_Item(link["thing"], {}).named, "reason": PASSAGE_REMOVED}))
        return found


def _version(row: dict) -> str:
    return row["version"]


def _joined(rows: Iterable[dict]) -> _Item:
    """One record or link as these entries for it give it, a later version's value over an earlier one's."""
    rows = sorted(rows, key=_version)
    item = _Item(rows[0]["thing"], {})
    for r in rows:
        item.props.update(r["properties"])
        (item.unsure.update if r["version"] == _BEFORE else item.unsure.difference_update)(r["properties"])
    return item


def _latest(rows: Iterable[dict], *, empty: bool = False) -> dict:
    """What these entries for one record say, value by value; the latest wins, so its values come from one document as
    far as that one gives them. `empty`: a value one of them says there is none of counts, as None."""
    return {p: v for r in sorted(rows, key=_version) for p, v in r["properties"].items() if empty or v is not None}


def _values(row: dict) -> dict:
    """A stored record's own values."""
    return {p: v for p, v in row.items() if not p.startswith("@") and v is not None}


def _same(a: Any, b: Any) -> bool:
    return a == b or json.dumps(a, default=str) == json.dumps(b, default=str)


def _is_replaced(row: dict, replaced: Mapping[str, str]) -> bool:
    return row["version"] < replaced.get(row["document_id"], "")


def _document_of(span_id: Any) -> Optional[str]:
    """The document of a cited passage (`<document>:<chunk index>:<hash>#<span index>`); None without a citation."""
    return span_id.rsplit(":", 2)[0] if isinstance(span_id, str) and span_id else None


def _unique(entries: Iterable[dict]) -> list[dict]:
    return list({json.dumps(e, sort_keys=True): e for e in entries}.values())
