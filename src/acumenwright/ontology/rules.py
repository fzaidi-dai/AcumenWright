"""A pack's rules, applied to records before they are written (gap G10).

A pack states its rules as SHACL shapes. A shape applies when it targets a record or link type the pack declares: the
`eng:KgVertexType` or `eng:KgStructuralEdge` node itself, the class it `eng:declares`, or a parent of either. A path
in a shape is matched by its last part: `ex:unit` reads the property `unit`, and `ex:OF_BATCH` the links named
`OF_BATCH`. A rule on a link type reads the properties that type lists with `eng:kgProperty`, and its two ends as
`eng:from` and `eng:to`.

The shape's severity decides what happens to a record or link that breaks it, so the author of the ontology sets how
strict each rule is: `sh:Violation` (SHACL's default) keeps it out, `sh:Warning` marks it AMBIGUOUS, `sh:Info` only
reports. Set it inside the `sh:property` block it is for: SHACL does not pass a shape's severity down to its
properties."""

from __future__ import annotations

import logging
import math
import os
import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Any, Iterable, Literal as OneOf, Optional, Sequence
from urllib.parse import quote

from rdflib import OWL, RDF, RDFS, SH, BNode, Graph, Literal, URIRef

from acumenwright.contracts.provenance import ConfidenceTag
from acumenwright.ontology.pack_schema import _eng, declared_properties, read_pack
from acumenwright.store.seam import KgEdge, KgNode

_log = logging.getLogger(__name__)
_SEVERITY = {SH.Warning: "warning", SH.Info: "info"}  # anything else is a violation, SHACL's default
_NOT_SUPPORTED = (SH.sparql, SH.js, SH.rule, SH.target)
_NAMES_A_PROPERTY = (SH.equals, SH.disjoint, SH.lessThan, SH.lessThanOrEquals)  # beside `sh:path`
_PROVENANCE = {"span_id", "confidence"}  # the engine reads these on any record or link
_DOUBLE = ("DOUBLE", "FLOAT")
_FROM, _TO = _ENDS = (_eng("from"), _eng("to"))  # a link's two ends


@dataclass(frozen=True)
class RuleBreach:
    """One record or link that broke one rule. `type` and `key` name it (a link's key is `<from key> -> <to key>`);
    `rule` is the shape's IRI and `message` its `sh:message` (or SHACL's own words). `name` is the property or link
    the rule reads and `value` what it found there, each None when the rule is about neither."""

    severity: OneOf["violation", "warning", "info"]
    type: str
    key: str
    rule: str
    message: str
    name: Optional[str] = None
    value: Optional[str] = None


@dataclass(frozen=True)
class RuleCheck:
    """What checking records gave: the `nodes` and `edges` that may be written, in the order given, and every breach.
    A record that broke a `violation` is not in `nodes`, and no edge in `edges` touches it; a link that broke one is not
    in `edges`. `undeclared` names, by type, the properties given that the pack does not list for that type: a
    misspelling, or one missing from the pack."""

    nodes: list[KgNode] = field(default_factory=list)
    edges: list[KgEdge] = field(default_factory=list)
    breaches: list[RuleBreach] = field(default_factory=list)
    undeclared: dict[str, list[str]] = field(default_factory=dict)


@dataclass(frozen=True)
class Stored:
    """What the graph already holds that a check needs: records by `(type, key as text)`, and links."""

    records: dict[tuple[str, str], dict] = field(default_factory=dict)
    links: list[KgEdge] = field(default_factory=list)


@dataclass(frozen=True)
class GroupsChecked:
    """`PackRules.check_groups`: each group's records that may be written, and those refused; the breaches, the
    `undeclared` names, and what the graph holds of refused ones from the same document: records as `(type, key field, key)`, and links."""

    groups: list[tuple[list[KgNode], list[KgEdge]]]
    refused: list[tuple[list[KgNode], list[KgEdge]]]
    breaches: list[RuleBreach]
    undeclared: dict[str, list[str]]
    old_records: list[tuple[str, str, Any]]
    old_links: list[KgEdge]


def _local(iri: Any) -> str:
    return re.split(r"[#/]", str(iri))[-1]


class PackRules:
    """The rules of one pack that apply to its record and link types (`load_pack_rules`). `unused` names the shapes that
    target no declared type: a misspelt target, or rules a product checks itself."""

    def __init__(self, path: str) -> None:
        pack = read_pack(path, format="turtle")
        self._records = _Types(pack, "KgVertexType", "vertexName")
        self._links = _Types(pack, "KgStructuralEdge", "edgeName")
        self._shapes = Graph()
        self._shape_of: dict[Any, Any] = {}  # an unnamed part of a shape -> the shape's name
        self._iris: dict[str, set[URIRef]] = defaultdict(set)  # property or link name -> the IRIs the rules call it
        self.ruled_links: set[str] = set()  # the link types a rule targets
        self.links_read: set[tuple[str, str]] = set()  # the links the rules follow, each "out" or "in"
        self.hops: float = 0  # how many links away from a record a rule reads, at most
        self.record_properties, self.link_properties = self._records.properties, self._links.properties
        self.key_fields = {str(pack.value(v, _eng("vertexName"))): str(key)
                           for v, key in pack.subject_objects(_eng("uniqueIndexOn"))}
        self.unused = self._read_shapes(pack)
        if self.unused:
            _log.warning("%s: %d rules target no type the pack declares, so they are not applied: %s%s", path,
                         len(self.unused), ", ".join(self.unused[:3]), ", ..." if len(self.unused) > 3 else "")
        if self._shapes:
            try:
                # an empty record and link of each type, so a malformed rule fails here and not at the first document
                links = [KgEdge(name, "", "", "", "", "", "", {}) for name in self.ruled_links]
                self._breaches({(name, ""): {} for name in self._records.properties}, list(enumerate(links)))
            except Exception as exc:
                raise ValueError(f"{path}: a rule cannot be read: {exc}") from exc

    def _read_shapes(self, pack: Graph) -> tuple[str, ...]:
        targets: dict[Any, set] = defaultdict(set)
        for shape, cls in pack.subject_objects(SH.targetClass):
            targets[shape].add(cls)
        classes_too = {RDFS.Class, OWL.Class, _eng("KgVertexType"), _eng("KgStructuralEdge")}
        for shape in pack.subjects(RDF.type, SH.NodeShape):  # a class may be its own shape
            if classes_too & set(pack.objects(shape, RDF.type)):
                targets[shape].add(shape)
        unused = []
        for shape, classes in targets.items():
            records, links = self._records.targeted_by(classes), self._links.targeted_by(classes)
            if not records and not links:
                unused.append(str(shape))
                continue
            self.ruled_links |= links
            self._keep(pack, shape, records, links)
            self.hops = max(self.hops, self._hops(pack, shape, ()))
            for cls in classes:
                self._shapes.add((shape, SH.targetClass, cls))
        return tuple(sorted(unused))

    def _keep(self, pack: Graph, shape: Any, records: set[str], links: set[str]) -> None:
        """Copy `shape` and all it refers to, checking that each name it reads is one its target has. What a property
        leads to (`sh:node`, or the later steps of a path) may be a record of any type."""
        owners = ", ".join(sorted(records | links))
        any_record = self._records.names() | self._links.properties.keys()
        own = self._records.names(records) | (self._links.properties.keys() if records else set()) \
            | self._links.names(links)

        def note(iri: URIRef, on_target: bool) -> None:
            name = _local(iri)
            if on_target and links and iri in _ENDS:
                return
            if name not in (own if on_target else any_record):
                raise ValueError(f"rule {shape} reads {name!r}, which the pack does not declare for {owners}")
            self._iris[name].add(iri)

        waiting, seen = [(shape, True)], set()  # a part of the shape, and whether it is about the target itself
        while waiting:
            node, on_target = waiting.pop()
            if (node, on_target) in seen:
                continue
            seen.add((node, on_target))
            self._shape_of[node] = node if isinstance(node, URIRef) else shape
            path = pack.value(node, SH.path)
            if path is not None:
                is_sequence = (path, RDF.first, None) in pack
                for i, iri in enumerate(_path_iris(pack, path)):
                    note(iri, on_target and not (is_sequence and i > 0))
            for predicate, value in pack.predicate_objects(node):
                if predicate in _NOT_SUPPORTED:
                    raise ValueError(f"rule {shape}: sh:{_local(predicate)} is not supported; "
                                     "check it in your own code")
                self._shapes.add((node, predicate, value))
                if predicate in _NAMES_A_PROPERTY:
                    note(value, on_target)
                if isinstance(value, BNode) or _is_shape(pack, value):
                    waiting.append((value, on_target and path is None))

    def _hops(self, pack: Graph, node: Any, above: tuple) -> float:
        """The most links a rule follows below `node`, noting each link and its direction."""
        path = pack.value(node, SH.path)
        steps = [] if path is None else [(_local(iri), direction) for iri, direction in _links_in(pack, path)
                                         if _local(iri) in self.link_properties]
        self.links_read.update(steps)
        parts = [v for v in pack.objects(node) if v not in above and v != path
                 and (isinstance(v, BNode) or _is_shape(pack, v))]
        repeats = bool(steps) and _repeats(pack, path)
        return (math.inf if repeats else len(steps)) + max(
            (self._hops(pack, part, (*above, node)) for part in parts), default=0)

    @property
    def applies(self) -> bool:
        """Whether any rule applies to a type the pack declares."""
        return bool(self._shapes)

    def names_read(self, properties: Iterable[str]) -> list[str]:
        """Those of `properties` that a rule reads."""
        return sorted(set(properties) & self._iris.keys())

    def check(self, nodes: Iterable[KgNode], edges: Iterable[KgEdge] = (), *,
              stored: Optional[Stored] = None) -> RuleCheck:
        """Check `nodes` and `edges` together, as they would be once written. `stored` is what the graph already holds
        (`read_stored`); without it a rule sees only what is given here. Several nodes with one key are checked as the
        one record they become."""
        checked = self.check_groups([(nodes, edges)], stored=stored)
        [(kept_nodes, kept_edges)] = checked.groups
        return RuleCheck(kept_nodes, kept_edges, checked.breaches, checked.undeclared)

    def check_groups(self, groups: Iterable[tuple[Iterable[KgNode], Iterable[KgEdge]]], *,
                     stored: Optional[Stored] = None, document: Optional[str] = None) -> GroupsChecked:
        """`check` over the records of several groups together (a document's units), each kept in its own group. With
        `document`, the result also names what the graph holds of a refused record or link from that same document."""
        stored = stored or Stored()
        groups = [(list(nodes), list(edges)) for nodes, edges in groups]
        nodes = [(group, n) for group, (group_nodes, _) in enumerate(groups) for n in group_nodes]
        edges = [(group, e) for group, (_, group_edges) in enumerate(groups) for e in group_edges]
        undeclared = self._undeclared([n for _, n in nodes], [e for _, e in edges])
        stored_links = {link_ends(link): link for link in stored.links}
        # a write sets the values it gives and keeps the others, so that is what is judged
        numbered = [(i, replace(e, props={**stored_links[link_ends(e)].props, **e.props})
                     if link_ends(e) in stored_links else e) for i, (_group, e) in enumerate(edges)]
        key_fields = {_key(n): (n.key_field, n.props.get(n.key_field)) for _, n in nodes}
        found: dict[RuleBreach, None] = {}
        refused: set = set()  # a record's (type, key), or a link's number
        doubtful: set = set()
        old_records: dict[tuple[str, str], None] = {}
        old_links: dict[tuple, KgEdge] = {}
        while self._shapes:  # refusing a link or a record can break a rule on what it was linked to
            records: dict[tuple[str, str], dict] = {}
            for _group, n in nodes:
                records.setdefault(_key(n), dict(stored.records.get(_key(n), {}))).update(n.props)
            context = Stored({key: props for key, props in stored.records.items()
                              if key not in records and key not in old_records},
                             [link for link in stored.links if link_ends(link) not in old_links
                              and not {_from(link), _to(link)} & old_records.keys()])
            breaches = self._breaches(records, numbered, context)
            found.update((breach, None) for _subject, breach in breaches)
            doubtful |= {subject for subject, breach in breaches if breach.severity == "warning"}
            newly = {subject for subject, breach in breaches if breach.severity == "violation"}
            if not newly:
                break
            refused |= newly
            for subject in sorted(newly, key=str) if document is not None else ():
                if isinstance(subject, tuple):
                    if _cites(stored.records.get(subject), document):
                        old_records[subject] = None
                else:
                    link = stored_links.get(link_ends(edges[subject][1]))
                    if link is not None and _link_cites(link, stored, document):
                        old_links[link_ends(link)] = link
            nodes = [(group, n) for group, n in nodes if _key(n) not in refused]
            numbered = [(i, e) for i, e in numbered if not {i, _from(e), _to(e)} & refused]
        kept: list[tuple[list[KgNode], list[KgEdge]]] = [([], []) for _ in groups]
        left_out: list[tuple[list[KgNode], list[KgEdge]]] = [([], []) for _ in groups]
        for group, (group_nodes, _) in enumerate(groups):
            for n in group_nodes:
                if _key(n) in refused:
                    left_out[group][0].append(n)
                else:
                    kept[group][0].append(_marked(n) if _key(n) in doubtful else n)
        staying = {i for i, _judged in numbered}
        for i, (group, e) in enumerate(edges):
            if i in staying:
                kept[group][1].append(_marked(e) if i in doubtful else e)
            else:
                left_out[group][1].append(e)
        return GroupsChecked(kept, left_out, list(found), undeclared,
                             [(key[0], *key_fields[key]) for key in old_records], list(old_links.values()))

    def _undeclared(self, nodes: list[KgNode], edges: list[KgEdge]) -> dict[str, list[str]]:
        """The property names given for a type that lists its properties and does not list these."""
        out: dict[str, set[str]] = defaultdict(set)
        for given, listed in ((nodes, self.record_properties), (edges, self.link_properties)):
            for record in given:
                if listed.get(record.type):
                    out[record.type] |= record.props.keys() - listed[record.type].keys() - _PROVENANCE
        return {name: sorted(names) for name, names in sorted(out.items()) if names}

    def _breaches(self, records: dict[tuple[str, str], dict],
                  numbered: Sequence[tuple[int, KgEdge]], context: Stored = Stored()) -> list[tuple[Any, RuleBreach]]:
        """Each breach with its subject: a record's `(type, key)`, or a link's number."""
        from pyshacl import validate

        data = Graph()
        subjects: dict[URIRef, tuple[Any, str, str]] = {}  # node -> subject, type, key
        for (type_name, key), props in records.items():
            if type_name not in self._records.properties:  # the engine's own records
                continue
            node = self._record(data, type_name, key)
            subjects[node] = ((type_name, key), type_name, key)
            self._describe(data, node, props, self._records.properties[type_name])
        for (type_name, key), props in context.records.items():  # read by the rules, never judged
            if type_name in self._records.properties:
                self._describe(data, self._record(data, type_name, key), props, self._records.properties[type_name])
        for e in context.links:
            for iri in self._iris.get(e.type, ()):
                data.add((self._record(data, *_from(e)), iri, self._record(data, *_to(e))))
        for i, e in numbered:
            iris, ruled = self._iris.get(e.type, ()), e.type in self.ruled_links
            if not iris and not ruled:
                continue
            start = self._record(data, e.from_type, e.from_key)
            end = self._record(data, e.to_type, e.to_key)
            for iri in iris:
                data.add((start, iri, end))
            if ruled:  # RDF gives a link no place for values, so here the link is a node of its own
                node = URIRef(f"urn:link:{i}")
                subjects[node] = (i, e.type, f"{e.from_key} -> {e.to_key}")
                data.add((node, _FROM, start))
                data.add((node, _TO, end))
                for cls in self._links.classes[e.type]:
                    data.add((node, RDF.type, cls))
                self._describe(data, node, e.props, self._links.properties[e.type])
        _conforms, report, _text = validate(data, shacl_graph=self._shapes, inference="none")
        if isinstance(report, Exception):
            raise report
        out = []
        for result in report.objects(None, SH.result):
            focus = report.value(result, SH.focusNode)
            if focus not in subjects:  # the other end of a link, which is not being written
                continue
            subject, type_name, key = subjects[focus]
            path, value = report.value(result, SH.resultPath), report.value(result, SH.value)
            out.append((subject, RuleBreach(
                severity=_SEVERITY.get(report.value(result, SH.resultSeverity), "violation"), type=type_name, key=key,
                rule=str(self._shape_of.get(report.value(result, SH.sourceShape), "")),
                message=str(report.value(result, SH.resultMessage)),
                name=_local(path) if isinstance(path, URIRef) else None, value=None if value is None else str(value))))
        return sorted(out, key=lambda b: (b[1].type, b[1].key, b[1].rule, b[1].name or "", b[1].message))

    def _record(self, data: Graph, type_name: str, key: Any) -> URIRef:
        node = URIRef(f"urn:record:{type_name}:{quote(str(key), safe='')}")
        for cls in self._records.classes.get(type_name, ()):
            data.add((node, RDF.type, cls))
        return node

    def _describe(self, data: Graph, node: URIRef, props: dict, declared: dict[str, str]) -> None:
        for name in props.keys() & self._iris.keys():
            for value in _values(props[name], declared.get(name)):
                for iri in self._iris[name]:
                    data.add((node, iri, value))


class _Types:
    """The record types, or the link types, a pack declares: `properties` gives each type's `{property: SQL type}` and
    `classes` every class a rule may target it by."""

    def __init__(self, pack: Graph, kind: str, name_property: str) -> None:
        self.properties: dict[str, dict[str, str]] = {}
        self.classes: dict[str, set] = {}
        for declaration in pack.subjects(RDF.type, _eng(kind)):
            name = str(pack.value(declaration, _eng(name_property)))
            self.properties[name] = dict(declared_properties(pack, declaration))
            self.classes[name] = {parent for cls in (declaration, *pack.objects(declaration, _eng("declares")))
                                  for parent in pack.transitive_objects(cls, RDFS.subClassOf)}

    def targeted_by(self, classes: set) -> set[str]:
        return {name for name, own in self.classes.items() if own & classes}

    def names(self, types: Optional[set[str]] = None) -> set[str]:
        """The property names of `types`, or of every type."""
        return {p for name, props in self.properties.items() if types is None or name in types for p in props}


def _from(edge: KgEdge) -> tuple[str, str]:
    return edge.from_type, str(edge.from_key)


def _to(edge: KgEdge) -> tuple[str, str]:
    return edge.to_type, str(edge.to_key)


def link_ends(edge: KgEdge) -> tuple:
    """What makes a stored link the same link: its type and its two ends."""
    return edge.type, _from(edge), _to(edge)


def _cites(props: Optional[dict], document: str) -> bool:
    """Whether a stored record or link cites a span of `document` (`<document>:<chunk index>:<hash>#<span index>`)."""
    span_id = (props or {}).get("span_id")
    return isinstance(span_id, str) and span_id.rsplit(":", 2)[0] == document


def _link_cites(link: KgEdge, stored: Stored, document: str) -> bool:
    """A link's own citation decides; without one, its ends do: one cites `document` and neither another document."""
    if link.props.get("span_id"):
        return _cites(link.props, document)
    ends = [stored.records.get(end) or {} for end in (_from(link), _to(link))]
    cited = [end for end in ends if end.get("span_id")]
    return bool(cited) and all(_cites(end, document) for end in cited)


def _key(node: KgNode) -> tuple[str, str]:
    return node.type, str(node.props.get(node.key_field))  # a key as text, since a link may name 5 as "5"


def _marked(record: Any) -> Any:
    """A copy of a node or an edge with its confidence, if it carries one, made AMBIGUOUS."""
    if not record.props.get("confidence"):
        return record
    return replace(record, props={**record.props, "confidence": ConfidenceTag.AMBIGUOUS.value})


def _is_shape(pack: Graph, node: Any) -> bool:
    return any(predicate.startswith(str(SH)) for predicate in pack.predicates(node))


def _path_iris(pack: Graph, path: Any) -> list[URIRef]:
    """The IRIs a SHACL path reads, in order: itself, or those inside a sequence, an inverse or an alternative."""
    if isinstance(path, URIRef):
        return [] if path in (RDF.type, RDF.nil) else [path]
    if (path, RDF.first, None) in pack:
        return [iri for step in pack.items(path) for iri in _path_iris(pack, step)]
    return [iri for part in pack.objects(path) for iri in _path_iris(pack, part)]


def _links_in(pack: Graph, path: Any, direction: str = "out") -> list[tuple[URIRef, str]]:
    """The IRIs a SHACL path reads, each with the direction it follows a link of that name in."""
    if isinstance(path, URIRef):
        return [(path, direction)]
    if (path, RDF.first, None) in pack:
        return [found for step in pack.items(path) for found in _links_in(pack, step, direction)]
    turned = "in" if direction == "out" else "out"
    return [found for predicate, part in pack.predicate_objects(path)
            for found in _links_in(pack, part, turned if predicate == SH.inversePath else direction)]


def _repeats(pack: Graph, path: Any) -> bool:
    """Whether a path follows a link any number of times (`sh:zeroOrMorePath`, `sh:oneOrMorePath`)."""
    if isinstance(path, URIRef):
        return False
    return any(predicate in (SH.zeroOrMorePath, SH.oneOrMorePath) or _repeats(pack, part)
               for predicate, part in pack.predicate_objects(path))


def _values(value: Any, sql_type: Optional[str]) -> list[Literal]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        return [v for item in value for v in _values(item, None)]
    if sql_type in _DOUBLE and isinstance(value, int) and not isinstance(value, bool):
        value = float(value)  # what the store will hold
    return [Literal(value)]


@lru_cache(maxsize=16)
def _load(path: str, _modified: int) -> PackRules:
    return PackRules(path)


def load_pack_rules(path: str) -> PackRules:
    """The rules in a pack's `.ttl`, read once and again when the file changes. Raises `ValueError` for a rule that
    cannot work: one that is malformed, reads a name the pack does not declare, or uses SPARQL or JavaScript."""
    return _load(str(path), os.stat(path).st_mtime_ns)
