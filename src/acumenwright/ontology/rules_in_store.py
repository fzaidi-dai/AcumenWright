"""What the graph already holds that bears on a rule check: the stored copies of the records and links being checked,
and the linked records the rules read (ADR-0170). Only what a rule can reach is read."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

from acumenwright.ontology.rules import PackRules, Stored, link_ends
from acumenwright.store.seam import KgEdge, KgNode

_BATCH = 500  # keys per query


def read_stored(store: Any, rules: PackRules, nodes: Iterable[KgNode], edges: Iterable[KgEdge]) -> Stored:
    """The stored records and links `rules` could read when they judge `nodes` and `edges`; empty for a pack without
    rules."""
    if not rules.applies:
        return Stored()
    records: dict[tuple[str, str], dict] = {}
    links: dict[tuple, KgEdge] = {}  # by its ends: a link read with its values is not replaced by one read without
    edges = list(edges)
    key_fields = dict(rules.key_fields)
    waiting: dict[str, set] = defaultdict(set)  # record type -> the keys to read next
    given = [(n.type, n.key_field, n.props.get(n.key_field)) for n in nodes]
    for e in edges:
        given += [(e.from_type, e.from_key_field, e.from_key), (e.to_type, e.to_key_field, e.to_key)]
    for type_name, key_field, key in given:
        if type_name in rules.record_properties and key is not None:
            key_fields[type_name] = key_field
            waiting[type_name].add(key)
    seen = {type_name: set(keys) for type_name, keys in waiting.items()}
    _read_given_links(store, rules, edges, links)
    hop = 0
    while waiting:
        reached: dict[str, set] = defaultdict(set)
        for type_name, keys in waiting.items():
            _read_records(store, rules, type_name, key_fields[type_name], keys, records)
            if hop < rules.hops:
                for far_type, far_key in _read_links(store, rules, key_fields, type_name, keys, links):
                    if far_key not in seen.setdefault(far_type, set()):
                        seen[far_type].add(far_key)
                        reached[far_type].add(far_key)
        waiting, hop = reached, hop + 1
    return Stored(records, list(links.values()))


def _batches(keys: Iterable) -> Iterable[list]:
    keys = sorted(keys, key=str)
    return (keys[i:i + _BATCH] for i in range(0, len(keys), _BATCH))


def _read_records(store: Any, rules: PackRules, type_name: str, key_field: str, keys: set,
                  records: dict) -> None:
    fields = list(dict.fromkeys([key_field, "span_id", *rules.names_read(rules.record_properties[type_name])]))
    for some in _batches(keys):
        for row in store.kg_read(type_name, where={key_field: some}, fields=fields):
            records[type_name, str(row[key_field])] = row


def _read_given_links(store: Any, rules: PackRules, edges: list[KgEdge], links: dict) -> None:
    """The stored copies of the links a rule judges, with their values."""
    by_ends: dict[tuple, dict[Any, set]] = defaultdict(lambda: defaultdict(set))
    for e in edges:
        if e.type in rules.ruled_links:
            by_ends[e.type, e.from_type, e.from_key_field, e.to_type, e.to_key_field][e.from_key].add(e.to_key)
    for (name, from_type, from_field, to_type, to_field), targets in by_ends.items():
        properties = ["span_id", *(p for p in rules.names_read(rules.link_properties[name]) if p != "span_id")]
        select = {"from_key": f"c.{from_field}", "to_key": f"v.{to_field}", "to_type": "v.@type",
                  **{f"p_{p}": f"e.{p}" for p in properties}}
        for some in _batches(targets):
            wanted = sorted({key for from_key in some for key in targets[from_key]}, key=str)
            for row in store.kg_edges(from_type, where={from_field: some}, edge_type=name,
                                      target_where={to_field: wanted}, select=select):
                if row["to_type"] == to_type:
                    link = KgEdge(name, from_type, from_field, row["from_key"], to_type, to_field, row["to_key"],
                                  {p: row[f"p_{p}"] for p in properties})
                    links[link_ends(link)] = link


def _read_links(store: Any, rules: PackRules, key_fields: dict[str, str], type_name: str, keys: set,
                links: dict) -> Iterable[tuple[str, Any]]:
    """Add the links the rules follow from these records, and give the record at each far end."""
    key_field = key_fields[type_name]
    select = {"key": f"c.{key_field}", "far_type": "v.@type",
              **{f"far_{f}": f"v.{f}" for f in set(key_fields.values())}}
    for name, direction in sorted(rules.links_read):
        for some in _batches(keys):
            for row in store.kg_edges(type_name, where={key_field: some}, edge_type=name, direction=direction,
                                      select=select):
                far_type = row["far_type"]
                if far_type not in rules.record_properties or far_type not in key_fields:
                    continue  # an engine record (a span, a document), which no rule describes
                far_field = key_fields[far_type]
                near, far = (type_name, key_field, row["key"]), (far_type, far_field, row[f"far_{far_field}"])
                start, end = (near, far) if direction == "out" else (far, near)
                link = KgEdge(name, *start, *end, {})
                links.setdefault(link_ends(link), link)
                yield far_type, far[2]
