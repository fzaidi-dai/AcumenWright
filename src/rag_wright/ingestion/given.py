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
from typing import Any, Iterable, Iterator, Mapping, Optional

from rag_wright.ontology.pack_schema import load_kg_schema
from rag_wright.ontology.rules import Stored
from rag_wright.store.arcadedb import DOCUMENT_TYPE, ENTITY_TYPE, GIVEN_TYPE, REL_EDGE_TYPE, SPAN_TYPE
from rag_wright.store.seam import KgEdge, KgNode

_BATCH = 500  # keys per query
_REMOVED = "~"  # sorts after every version: the document is gone, so every version of it is an earlier one
_LINK_FIELDS = ("type", "from_type", "from_key_field", "from_key", "to_type", "to_key_field", "to_key")

ANOTHER_DOCUMENT = "another document also gave it"
LINKED_FROM_ANOTHER = "a record another document gave is linked to it"
CHANGED_SINCE = "its value was changed after the document was read"
PASSAGE_REMOVED = "it cites a passage that was removed"
LINK_REMOVED = "a record it was linked to was removed"
NEWER = "a newer reading of the document has started"
BEFORE_THE_LIST = "it was ingested before the engine listed what each document gives"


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
    """What cleaning up after one document did: see the `DocumentReport` fields of the same names."""

    removed: list[dict] = field(default_factory=list)
    kept: list[dict] = field(default_factory=list)
    passages: list[str] = field(default_factory=list)


@dataclass
class _Item:
    """One record or link on a document's list, with the values it was given."""

    thing: dict  # `{type, key_field, key}`, or `_LINK_FIELDS`
    props: dict

    @property
    def is_link(self) -> bool:
        return "from_key" in self.thing

    @property
    def named(self) -> dict:
        """As the report names it, and as a `RuleBreach` does."""
        t = self.thing
        return {"type": t["type"], "key": f"{t['from_key']} -> {t['to_key']}" if self.is_link else str(t["key"])}


def _subject(*parts: Any) -> str:
    """The same text for the same record or link, whichever document gives it."""
    return json.dumps([str(p) for p in parts], ensure_ascii=False)


def _link_subject(e: KgEdge) -> str:
    return _subject(e.type, e.from_type, e.from_key, e.to_type, e.to_key)


def _batches(keys: Iterable) -> Iterator[list]:
    keys = sorted(set(keys), key=str)
    return (keys[i:i + _BATCH] for i in range(0, len(keys), _BATCH))


class GivenRecords:
    """The lists of one workspace's store."""

    def __init__(self, store: Any) -> None:
        self.store = store

    # --- writing a list ---

    def open(self, doc_id: str) -> str:
        """Start a new version of the document's list, before anything of it is stored. Versions sort by time."""
        version = f"{time.time_ns():020d}-{uuid.uuid4().hex[:8]}"
        self.store.kg_write([self._row(doc_id, version, "document", _subject(DOCUMENT_TYPE, doc_id), {}, {})])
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
        self.store.kg_write([self._row(doc_id, version, "link" if i.is_link else "record", subject, i.thing, i.props)
                             for subject, i in items.items()])

    @staticmethod
    def _row(doc_id: str, version: str, kind: str, subject: str, thing: dict, props: dict) -> KgNode:
        given_key = hashlib.sha256("\n".join((doc_id, version, subject)).encode()).hexdigest()
        return KgNode(GIVEN_TYPE, "given_key", {
            "given_key": given_key, "document_id": doc_id, "version": version, "kind": kind, "subject": subject,
            "thing": json.dumps(thing, ensure_ascii=False, default=str),
            "properties": json.dumps(props, ensure_ascii=False, default=str)})

    # --- reading the lists ---

    def _rows(self, **selection: Any) -> list[dict]:
        rows = self.store.kg_read(GIVEN_TYPE, fields=["given_key", "document_id", "version", "kind", "subject", "thing",
                                                      "properties"], **selection)
        return [{**r, "thing": json.loads(r["thing"]), "properties": json.loads(r["properties"])} for r in rows]

    def _givers(self, subjects: Iterable[str]) -> dict[str, list[dict]]:
        """Every list entry for each of `subjects`, whichever document and version it is of."""
        found: dict[str, list[dict]] = defaultdict(list)
        for some in _batches(subjects):
            for row in self._rows(where={"subject": some}):
                found[row["subject"]].append(row)
        return found

    def _earlier(self, reading: Reading) -> list[dict]:
        rows = self._rows(where={"document_id": reading.doc_id}, key_range=("version", "", reading.version))
        return sorted(rows, key=lambda r: r["version"])

    # --- the rule check ---

    def without_replaced(self, stored: Stored, replaced: Mapping[str, str], extractions: Iterable[Any]) -> Stored:
        """`stored` as it will be once the earlier versions in `replaced` (document -> its new version) are cleaned up,
        so no rule counts a value on its way out. `extractions` are the records being checked."""
        giving = {_subject(n.type, n.props.get(n.key_field)) for x in extractions for n in x.nodes}
        giving |= {_link_subject(e) for x in extractions for e in x.edges}
        records = {_subject(*key): (key, props) for key, props in stored.records.items()}
        links = {_link_subject(link): link for link in stored.links}
        givers = self._givers([*records, *links])

        def left(subject: str, props: dict) -> Optional[dict]:
            live = [r for r in givers[subject] if not _is_replaced(r, replaced)]
            if len(live) == len(givers[subject]):
                return props
            if not live and subject not in giving:
                return None
            going = {p for r in givers[subject] for p in r["properties"]} - {p for r in live for p in r["properties"]}
            return {p: v for p, v in props.items() if p not in going}

        out = Stored()
        for subject, (key, props) in records.items():
            if (props := left(subject, props)) is not None:
                out.records[key] = props
        for subject, link in links.items():
            if (props := left(subject, link.props)) is not None:
                out.links.append(replace(link, props=props))
        return out

    def given_by_another(self, doc_id: str, subjects: Iterable[tuple]) -> set[tuple]:
        """Those of `subjects` (`(type, key)`, or a link's type and ends) that another document's list holds."""
        by_text = {_subject(*s): s for s in subjects}
        return {by_text[text] for text, rows in self._givers(by_text).items()
                if any(r["document_id"] != doc_id for r in rows)}

    # --- cleaning up ---

    def replaces(self, reading: Reading) -> tuple[bool, Optional[str]]:
        """Whether this reading replaces the document's earlier versions; and if not, why, when there is anything
        earlier to remove."""
        if reading.version is None:
            return False, None
        if self._has_newer(reading):
            return False, NEWER
        earlier = self._earlier(reading)
        old_records = any(r["kind"] != "document" for r in earlier)
        old_passages = self._old_passages(reading)
        why = reading.incomplete
        if why is None and old_passages and not earlier:
            why = BEFORE_THE_LIST
        if why is None and old_passages and not reading.passages:
            why = "the new version has no text"
        if why is None and old_records and not reading.gave:
            why = "no record was extracted from the new version"
        if why is None:
            return True, None
        return False, why if old_records or old_passages or self._old_embedded(reading) else None

    def _has_newer(self, reading: Reading) -> bool:
        return any(r["version"] > reading.version
                   for r in self._rows(where={"document_id": reading.doc_id, "kind": "document"}))

    def _old_passages(self, reading: Reading) -> list[str]:
        now = set(reading.passages)
        return [r["span_id"] for r in self.store.kg_read(SPAN_TYPE, where={"document_id": reading.doc_id},
                                                         fields=["span_id"]) if r["span_id"] not in now]

    def _carry_terms(self, reading: Reading, old: list[str]) -> None:
        """Keep the ontology terms accepted on a passage that only moved: its text is the same under a new id."""
        if not old or not reading.passages:
            return
        going, terms, places = set(old), defaultdict(set), defaultdict(list)
        for r in self.store.kg_read(SPAN_TYPE, where={"document_id": reading.doc_id},
                                    fields=["span_id", "text", "terms"]):
            has = json.loads(r.get("terms") or "[]")
            if r["span_id"] in going:
                terms[r["text"]].update(has)
            else:
                places[r["text"]].append((r["span_id"], set(has)))
        for text, wanted in terms.items():
            for span_id, has in places[text]:
                if wanted - has:
                    self.store.kg_update(SPAN_TYPE, set={"terms": json.dumps(sorted(wanted | has))},
                                         where={"span_id": span_id})

    def _old_embedded(self, reading: Reading) -> list[str]:
        now = set(reading.embedded)
        return [r["doc_id"] for r in self.store.kg_read(DOCUMENT_TYPE, where={"parent_doc_id": reading.doc_id},
                                                        fields=["doc_id"]) if r["doc_id"] not in now]

    def taken_out(self, reading: Reading) -> tuple[list[Reading], list[dict]]:
        """The embedded files the document no longer holds, and those inside them, each to be removed whole; and those
        that stay, as `DocumentReport.kept`."""
        gone, kept = [], []
        waiting = self._old_embedded(reading)
        while waiting:
            doc_id = waiting.pop()
            why = ("an embedded file of the new version could not be read, and may be this one"
                   if reading.embedded_skipped else None)
            if why is None and not self._rows(where={"document_id": doc_id, "kind": "document"}):
                why = BEFORE_THE_LIST
            if why is not None:
                kept.append({"type": DOCUMENT_TYPE, "key": doc_id, "reason": why})
                continue
            gone.append(Reading(doc_id, _REMOVED))
            waiting += self._old_embedded(gone[-1])
        return gone, kept

    def clean_up(self, reading: Reading, replaced: Mapping[str, str]) -> CleanUp:
        """Remove what only earlier versions of the document gave. `replaced` holds every document whose earlier
        versions this run replaces, so one document's old list does not keep what another's drops."""
        if self._has_newer(reading):  # it may have started since `replaces`, and its passages are not known here
            raise RuntimeError(NEWER)
        done = CleanUp()
        rows = self._earlier(reading)
        old: dict[str, _Item] = {}
        for r in rows:
            if r["kind"] != "document":
                old.setdefault(r["subject"], _Item(r["thing"], {})).props.update(r["properties"])
        givers = self._givers(old)
        gone: dict[str, _Item] = {}
        for subject, item in old.items():
            live = [r for r in givers[subject] if not _is_replaced(r, replaced)]
            if not live:
                gone[subject] = item
                continue
            still = {p for r in live for p in r["properties"]}
            self._remove_values(item, {p: v for p, v in item.props.items() if p not in still and v is not None}, done)
            if all(r["document_id"] != reading.doc_id for r in live):
                done.kept.append({**item.named, "reason": ANOTHER_DOCUMENT})
        self._remove_links([i for i in gone.values() if i.is_link], reading.doc_id, done)
        held = self._remove_records({s: i for s, i in gone.items() if not i.is_link}, reading.doc_id, replaced, done)
        done.passages = self._old_passages(reading)
        self._carry_terms(reading, done.passages)
        for some in _batches(done.passages):
            self.store.kg_delete(SPAN_TYPE, where={"span_id": some})
        if reading.version == _REMOVED:
            self.store.kg_delete(DOCUMENT_TYPE, where={"doc_id": reading.doc_id})
            done.removed.append({"type": DOCUMENT_TYPE, "key": reading.doc_id})
        # last, so a run that stops here does it all again; what is held stays listed, for the next reading to try
        for some in _batches(r["given_key"] for r in rows if r["subject"] not in held):
            self.store.kg_delete(GIVEN_TYPE, where={"given_key": some})
        return done

    def _remove_values(self, item: _Item, values: dict, done: CleanUp) -> None:
        """Take off the values the document no longer gives, unless something changed them since."""
        if not values:
            return
        if item.is_link:
            targets = [{"@rid": link["rid"]} for link in self._stored_links([item])]
        else:
            targets = [{item.thing["key_field"]: item.thing["key"]}]
        name, taken, changed = item.thing["type"], set(), set()
        for target in targets:
            for row in self.store.kg_read(name, where=target, fields=list(values)):
                for p, value in values.items():
                    if row.get(p) is None:
                        continue
                    # a scalar is compared by the database, which stored it by its declared type
                    same = {} if isinstance(value, (list, dict)) else {p: value}
                    if (same or row[p] in (value, json.dumps(value))) and self.store.kg_update(
                            name, set={p: None}, where={**target, **same}):
                        taken.add(p)
                    else:
                        changed.add(p)
        if taken:
            done.removed.append({**item.named, "properties": sorted(taken)})
        if changed:
            done.kept.append({**item.named, "properties": sorted(changed), "reason": CHANGED_SINCE})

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

    def _remove_links(self, items: list[_Item], doc_id: str, done: CleanUp) -> None:
        going: dict[str, _Item] = {}
        links = list(self._stored_links(items))
        unlisted = self._unlisted((link["span"] for link in links), doc_id)
        for link in links:
            if _document_of(link["span"]) in unlisted:
                done.kept.append({**link["item"].named, "reason": ANOTHER_DOCUMENT})
            else:
                going[link["rid"]] = link["item"]
        for name in {i.thing["type"] for i in going.values()}:
            for some in _batches(rid for rid, i in going.items() if i.thing["type"] == name):
                self.store.kg_delete(name, where={"@rid": some})
        done.removed += _unique(i.named for i in going.values())

    def _remove_records(self, items: dict[str, _Item], doc_id: str, replaced: Mapping[str, str],
                        done: CleanUp) -> set[str]:
        """Remove the records with the links left on them. Returns those that stay because another document's record is
        linked to them."""
        held: set[str] = set()
        by_type: dict[tuple, dict[str, str]] = defaultdict(dict)  # (type, key field) -> key as text -> subject
        for subject, i in items.items():
            by_type[i.thing["type"], i.thing["key_field"]][str(i.thing["key"])] = subject
        for (name, key_field), subjects in by_type.items():
            for some in _batches(items[s].thing["key"] for s in subjects.values()):
                stored = {str(r[key_field]): r for r in self.store.kg_read(name, where={key_field: some},
                                                                           fields=[key_field, "span_id"])}
                unlisted = self._unlisted((r.get("span_id") for r in stored.values()), doc_id)
                cited = {key for key, r in stored.items() if _document_of(r.get("span_id")) in unlisted}
                going = {key: r[key_field] for key, r in stored.items() if key not in cited}
                linked, cut = self._links_left(name, key_field, going, doc_id, replaced)
                for keys, reason in ((cited, ANOTHER_DOCUMENT), (linked, LINKED_FROM_ANOTHER)):
                    done.kept += [{"type": name, "key": key, "reason": reason} for key in sorted(keys)]
                held |= {subjects[key] for key in linked}
                done.kept += _unique({**record, "reason": LINK_REMOVED} for key, record in cut if key not in linked)
                going = {key: value for key, value in going.items() if key not in linked}
                self.store.kg_delete(name, where={key_field: list(going.values())})
                done.removed += [{"type": name, "key": key} for key in going]
        return held

    def _links_left(self, name: str, key_field: str, going: dict[str, Any], doc_id: str,
                    replaced: Mapping[str, str]) -> tuple[set[str], list[tuple[str, dict]]]:
        """What the links still on these records say: which of the records another document's record is linked to, and
        the records no document gave (a product's own step wrote them) that would lose a link, `(key, record)`."""
        touching = self._touching(name, key_field, list(going.values()))
        givers = self._givers({s for t in touching for s in (t["link"], t["far"])})
        linked, cut = set(), []
        for t in touching:
            if any(r["document_id"] != doc_id and not _is_replaced(r, replaced)
                   for s in (t["link"], t["far"]) for r in givers[s]):
                linked.add(t["key"])
            elif not givers[t["far"]]:
                cut.append((t["key"], t["far_named"]))
        return linked, cut

    def _unlisted(self, cited: Iterable[Any], doc_id: str) -> set[str]:
        """The other documents among those cited that have no list: a record's citation is all there is to say that
        such a document gave it."""
        documents = {d for d in map(_document_of, cited) if d and d != doc_id}
        listed = {r["document_id"] for some in _batches(documents)
                  for r in self._rows(where={"document_id": some, "kind": "document"})}
        return documents - listed

    def _key_fields(self) -> dict[str, str]:
        return {v.name: v.unique_index for pack in self.store.schema_packs() for v in load_kg_schema(pack)[0]
                if v.unique_index}

    def _touching(self, name: str, key_field: str, keys: list) -> list[dict]:
        """The links still on these records, with the pack's record at each far end."""
        out: list[dict] = []
        if not keys:
            return out
        key_fields = self._key_fields()
        far = {f"far_{f}": f"v.{f}" for f in set(key_fields.values())}
        for direction in ("out", "in"):
            for row in self.store.kg_edges(name, where={key_field: keys}, direction=direction,
                                           select={"key": f"c.{key_field}", "link": "e.@type", "far_type": "v.@type",
                                                   **far}):
                far_type = row["far_type"]
                if far_type not in key_fields:
                    continue  # an engine record (a passage, a document)
                near, end = (name, row["key"]), (far_type, row[f"far_{key_fields[far_type]}"])
                start, stop = (near, end) if direction == "out" else (end, near)
                out.append({"key": str(row["key"]), "far": _subject(*end), "link": _subject(row["link"], *start, *stop),
                            "far_named": {"type": far_type, "key": str(end[1])}})
        return out

    def citing(self, passages: Iterable[str]) -> list[tuple[str, dict]]:
        """What still cites these removed passages: `(passage, DocumentReport.kept entry)`."""
        passages = list(passages)
        if not passages:
            return []
        key_fields = self._key_fields()
        links = sorted({e for pack in self.store.schema_packs() for e in load_kg_schema(pack)[1]})
        ends = {f"{side}_{f}": f"{side}V().{f}" for side in ("out", "in") for f in set(key_fields.values())}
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
            for name in links:
                for row in self.store.kg_edges(edge_type=name, edge_where={"span_id": some}, select={
                        "span": "span_id", "out_type": "outV().@type", "in_type": "inV().@type", **ends}):
                    start, end = (row.get(f"{side}_{key_fields.get(row[f'{side}_type'])}") for side in ("out", "in"))
                    found.append((row["span"], {"type": name, "key": f"{start} -> {end}", "reason": PASSAGE_REMOVED}))
        return found


def _is_replaced(row: dict, replaced: Mapping[str, str]) -> bool:
    return row["version"] < replaced.get(row["document_id"], "")


def _document_of(span_id: Any) -> Optional[str]:
    """The document of a cited passage (`<document>:<chunk index>:<hash>#<span index>`); None without a citation."""
    return span_id.rsplit(":", 2)[0] if isinstance(span_id, str) and span_id else None


def _unique(entries: Iterable[dict]) -> list[dict]:
    return list({json.dumps(e, sort_keys=True): e for e in entries}.values())
