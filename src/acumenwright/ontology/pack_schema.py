"""ING-8b: the GENERIC pack-schema reader -- a domain pack declares its KG vertex types and structural edges in the
engine's meta-vocabulary (`eng:KgVertexType` / `eng:vertexName` / `eng:kgProperty` / `eng:uniqueIndexOn` /
`eng:KgStructuralEdge` / `eng:edgeName`); the store creates exactly what a pack declares (ADR-0067 P5b). Domain
concepts (a pack's own extra vocabulary, e.g. the contract pack's typed property edges) are read by that pack.

Ontology derivation's additions (OD-8, `emit_additions`) also annotate with `eng:`, which this reader ignores:
`eng:declares` (a vertex declaration to the class it stores), `eng:confidence` (a term's score) and `eng:evidence` (a
node with `eng:unit`, `eng:span` and the verbatim `eng:quote` a term rests on)."""

from __future__ import annotations

from dataclasses import dataclass

from rdflib import Graph, URIRef
from rdflib.namespace import RDF

_ENG = "https://acumenwright.local/ontology/engine#"
_OLD_ENG = "https://ragwright.local/ontology/engine#"  # the engine's old name; read with no end date (D4)


def _eng(frag: str):
    return URIRef(_ENG + frag)


def read_pack(path: str | None = None, *, data: str | None = None, format: str | None = None,
              into: Graph | None = None) -> Graph:
    """The graph of an ontology file (`path`) or of turtle text (`data`), added to `into` when given. The engine's
    vocabulary under its old address is read as the new one, so every pack must be read through here."""
    pack = Graph().parse(path, data=data, format=format or (None if data is None else "turtle"))
    for triple in [t for t in pack if any(_is_old(n) for n in t)]:
        pack.remove(triple)
        pack.add(tuple(_eng(n[len(_OLD_ENG):]) if _is_old(n) else n for n in triple))
    if into is None:
        return pack
    for prefix, address in pack.namespaces():
        into.bind(prefix, _ENG if str(address) == _OLD_ENG else address)
    into += pack
    return into


def _is_old(node: object) -> bool:
    return isinstance(node, URIRef) and node.startswith(_OLD_ENG)


@dataclass(frozen=True)
class KgVertexType:
    """ADR-0067 P5b: a domain KG vertex-type declaration the store creates -- name, its `(property, SQL type)`
    pairs, and the property to build a UNIQUE index on (if any)."""

    name: str
    properties: tuple[tuple[str, str], ...]
    unique_index: str | None


def declared_properties(g: Graph, declaration) -> tuple[tuple[str, str], ...]:
    """The `(property, SQL type)` pairs a vertex or edge declaration lists with `eng:kgProperty`."""
    return tuple(sorted((str(p).split(":", 1)[0], str(p).split(":", 1)[1])
                        for p in g.objects(declaration, _eng("kgProperty")) if ":" in str(p)))


def load_kg_schema(path: str) -> tuple[tuple[KgVertexType, ...], frozenset[str]]:
    """ADR-0067 P5b: the DOMAIN KG node/edge storage schema from the ttl -- `(vertex types, structural edge names)`.
    The engine infra (Chunk/Span/Entity) stays generic in store code; these domain types are pack-declared. Cached.
    `path` is the pack's own `.ttl`; there is no default pack."""
    g = read_pack(str(path), format="turtle")
    vertices = []
    for v in g.subjects(RDF.type, _eng("KgVertexType")):
        props = declared_properties(g, v)
        ui = g.value(v, _eng("uniqueIndexOn"))
        vertices.append(KgVertexType(name=str(g.value(v, _eng("vertexName"))), properties=props,
                                     unique_index=(str(ui) if ui is not None else None)))
    vertices.sort(key=lambda x: x.name)
    edges = frozenset(str(g.value(e, _eng("edgeName")))
                      for e in g.subjects(RDF.type, _eng("KgStructuralEdge")))
    return tuple(vertices), edges
