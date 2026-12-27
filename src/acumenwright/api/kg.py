"""EP-API-3 (ADR-0117): scoped KG access over the opaque workspace handle.

Thin wrappers that delegate to the handle's resolved store, so a product does generic typed-KG reads/writes (and
span-position lookups for citations) WITHOUT importing `ArcadeDBStore` or touching `ws._store`. The generic
`kg_read`/`kg_write` primitives already live on the store (DD-1a/b); this exposes them on the API.

**Names and values (PS-53).** Filter VALUES are always escaped, so they may come from a request. Every NAME -- a type,
a `where` / `key_range` / `set` / `fields` / `distinct` field, an `order_by` term, a `select` alias or expression,
a `KgNode` / `KgEdge` property -- is checked before any SQL is built: an identifier (letters, digits, underscores;
`@rid` / `@type` / `@in` / `@out` where a field is read), `order_by` as `field [ASC|DESC]` terms, a `kg_edges`
select as a field optionally on `c.` / `e.` / `v.` / `inV().` / `outV().`. Anything else raises `ValueError` and
nothing is sent, so a request-chosen field name cannot change the query. It CAN still name a field no record has:
the store is schema-flexible (undeclared properties are stored and read, the engine's own types carry some), so an
unknown field matches no rows rather than raising. A product that exposes a field choice checks it against the
fields it means to offer."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional

from acumenwright.api.workspace import WorkspaceHandle

if TYPE_CHECKING:
    from acumenwright.corpus.canonicalize import EntityRules
    from acumenwright.ontology.rules import RuleCheck

# the span-position fields a citation needs (NOT the dense vector) -- offsets + page/bbox provenance
_SPAN_POSITION_FIELDS = [
    "span_id", "parent_chunk_id", "span_index", "text", "primary_tag", "document_id",
    "doc_start", "doc_end", "pages", "bbox",
]


def kg_read(ws: WorkspaceHandle, node_type: str, *, where: Optional[dict] = None, fields: Optional[list] = None,
            distinct: Optional[str] = None, order_by: Optional[str] = None, limit: Optional[int] = None,
            key_range: Optional[tuple] = None) -> list[dict]:
    """Read typed nodes of `node_type` from the workspace (see `Store.kg_read`). Each `where` value is a scalar
    (equality), a list (membership; an empty list is scope-to-nothing -> `[]`), `NOT_NULL` (presence), a `Range`
    (comparisons, on any number of fields: `{"weight": Range(ge=180, le=220), "tensile": Range(gt=400)}`) or a
    `Contains` (a literal substring, case-insensitive unless `case_sensitive=True`; an empty field never matches:
    `{"composition": Contains("UHMWPE")}`); all
    filters are AND-ed and evaluated in the store. `key_range=(field, lo, hi)` is the half-open shorthand
    (`lo <= field < hi`). Then projection, distinct, order and limit. Every name is checked, never interpolated
    unchecked (the module docstring): a request-chosen field is safe, but an unknown one matches nothing."""
    return ws._store.kg_read(node_type, where=where, fields=fields, distinct=distinct, order_by=order_by, limit=limit,
                             key_range=key_range)


def kg_count(ws: WorkspaceHandle, type_name: str, *, where: Optional[dict] = None,
             key_range: Optional[tuple] = None) -> int:
    """The number of vertices or edges of `type_name` matching `where` / `key_range` (see `Store.kg_count`); `where`
    as in `kg_read`, `Range` and `Contains` values included."""
    return ws._store.kg_count(type_name, where=where, key_range=key_range)


def kg_delete(ws: WorkspaceHandle, type_name: str, *, where: Optional[dict] = None,
              key_range: Optional[tuple] = None) -> int:
    """Delete the matching vertices (with their edges) or edges of `type_name`; all of them when `where` and
    `key_range` are both None. Returns the number deleted (see `Store.kg_delete`)."""
    return ws._store.kg_delete(type_name, where=where, key_range=key_range)


def kg_update(ws: WorkspaceHandle, type_name: str, *, set: dict, where: Optional[dict] = None,
              key_range: Optional[tuple] = None) -> int:
    """Set fields on the matching vertices or edges of `type_name`, changing only rows where a set field differs;
    returns the number changed (see `Store.kg_update`)."""
    return ws._store.kg_update(type_name, set=set, where=where, key_range=key_range)


def kg_write(ws: WorkspaceHandle, nodes: list, edges: Any = (), *, ensure_edges: bool = False) -> None:
    """Upsert typed `nodes` + create typed `edges` in one transaction (see `Store.kg_write`). `nodes`/`edges` are
    `KgNode`/`KgEdge` (from `acumenwright.api`); the store encodes each field per its pack-declared type. A node type
    the workspace's schema does not declare fails the write. `ensure_edges=True` writes at most one edge per
    (type, from node, to node), the last props winning: what a domain `writer=` passes to match the default writer."""
    ws._store.kg_write(nodes, edges, ensure_edges=ensure_edges)


def check_records(ws: WorkspaceHandle, nodes: list, edges: Any = ()) -> "RuleCheck":
    """Check records against the rules (SHACL shapes) in the workspace's pack, before you write them. Writes nothing;
    call it from a tool or a writer, then pass what may be written to `kg_write`:

        checked = check_records(ws, nodes, edges)
        kg_write(ws, checked.nodes, checked.edges)

    A record that breaks an `sh:Violation` rule is left out with its links, and a link that breaks one is left out alone;
    either is marked AMBIGUOUS by an `sh:Warning` if it carries a confidence, and an `sh:Info` is only reported;
    `breaches` says which rule each broke. A record is judged as it would be once written: with the values and links the
    graph already holds for it, and the records those links lead to. `undeclared` names the properties you gave that the pack does not list for their type.
    A refused record's stored copy is left as it is. With no pack, or a pack without rules, the records come back
    unchanged. Raises `ValueError` for a rule that cannot work."""
    from acumenwright.ontology.rules import RuleCheck, load_pack_rules
    from acumenwright.ontology.rules_in_store import read_stored

    if ws.config.pack is None:
        return RuleCheck(list(nodes), list(edges))
    rules, nodes, edges = load_pack_rules(ws.config.pack), list(nodes), list(edges)
    return rules.check(nodes, edges, stored=read_stored(ws._store, rules, nodes, edges))


def kg_edges(ws: WorkspaceHandle, from_type: Optional[str] = None, *, where: Optional[dict] = None,
             key_range: Optional[tuple] = None, direction: str = "out", edge_type: Optional[str] = None,
             edge_where: Optional[dict] = None, target_where: Optional[dict] = None,
             select: dict) -> list[dict]:
    """Generic edge TRAVERSAL over the workspace (see `Store.kg_edges`): node-start out/in MATCH (by `where`
    equality/membership or an id-prefix `key_range`) or a direct edge scan; `select` projects `c.`/`e.`/`v.`
    expressions. The engine's relational/graph primitive on the API, so a domain's graph query never touches
    `ws._store`. (`NOT_NULL` from `acumenwright.api` is the presence filter.)"""
    return ws._store.kg_edges(from_type, where=where, key_range=key_range, direction=direction,
                              edge_type=edge_type, edge_where=edge_where, target_where=target_where, select=select)


def entities_by_name(ws: WorkspaceHandle, name: str, *, rules: Optional["EntityRules"] = None) -> list[dict]:
    """Resolve an entity NAME to every entity node it matches: `[{entity_id, name, entity_type}]` (the engine owns
    the surface-form normalization, so variants collapse to one id). One name can match several nodes (a resolved
    node + an unlinked ref sharing a clustering key) -- all are returned. `entity_id` is exactly the
    `start_entity_id` a graph traversal takes. The engine's generic entity-lookup primitive on the API. Pass the
    `EntityRules` your ingest clustered with (`rules=`), so the name is keyed the same way (its company forms)."""
    return ws._store.entities_by_name(name, rules=rules)


def span_positions(ws: WorkspaceHandle, document: str) -> list[dict]:
    """Every span of `document` with its position provenance, ordered by document position. Each row:
    `span_id`, `parent_chunk_id`, `span_index`, `text`, `primary_tag` (the span tagger's primary tag, "" if untagged),
    `document_id`, `doc_start` / `doc_end` (document-absolute offsets), `pages`, and `bbox` DECODED to a
    `(l, t, r, b)` tuple or None. The engine MECHANISM behind a product's citation/highlight types -- the product
    wraps these rows into its own presentation type (e.g. `SpanLocation`)."""
    from acumenwright.api.ids import decode_bbox
    from acumenwright.store.arcadedb import SPAN_TYPE

    rows = ws._store.kg_read(SPAN_TYPE, fields=_SPAN_POSITION_FIELDS, where={"document_id": document},
                             order_by="doc_start")
    return [{**r, "bbox": decode_bbox(r.get("bbox"))} for r in rows]


def span_search(ws: WorkspaceHandle, query: str, *, k: int = 10, documents: Optional[list] = None,
                tag: Optional[str] = None, dense_floor: int = 3) -> list:
    """Hybrid search over the workspace's span index (every ingested span, embedded dense and sparse): the two legs
    fused by Reciprocal Rank Fusion in the store, with the top `dense_floor` pure-dense spans guaranteed a place, so
    a strong semantic match a common-token query would push out of the fused pool is kept (0 turns it off). Returns
    up to `k` `SpanHit`s, best first, each citation-ready: `span_id`, `text`, `document_id`, `doc_start` /
    `doc_end`, `pages`, `bbox`, `primary_tag`, `rank`, and `found_by` (`"hybrid"` and/or `"dense"`). `documents`
    scopes it to those source documents in the store (`None` = all, `[]` = nothing); `tag` keeps one primary tag.
    No reranking: compose `BGEReranker` over the hits if you want one. Raises `RuntimeError` when the workspace
    has no embedder. Safe to call from several threads or requests at once: it shares the workspace's one embedder,
    which is thread-safe."""
    from acumenwright.capabilities.span_search import span_search as _search

    if ws.embedder is None:
        raise RuntimeError("span_search needs the workspace's embedder; this workspace was opened without one")
    return _search(query, store=ws._store, embedder=ws.embedder, k=k, documents=documents, tag=tag,
                   dense_floor=dense_floor)


async def aspan_search(ws: WorkspaceHandle, query: str, *, k: int = 10, documents: Optional[list] = None,
                       tag: Optional[str] = None, dense_floor: int = 3) -> list:
    """`span_search` off the event loop (the query embedding and the store calls block), for an async caller."""
    import asyncio

    return await asyncio.to_thread(span_search, ws, query, k=k, documents=documents, tag=tag,
                                   dense_floor=dense_floor)
