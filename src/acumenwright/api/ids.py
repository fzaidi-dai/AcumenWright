"""EP-API-3 (ADR-0117): engine id/format accessors.

So a product never parses engine id strings or storage formats itself (today the seam reimplements these, drifting
from the engine). Heavy deps are imported lazily so `import acumenwright.api` stays light (progressive loading)."""
from __future__ import annotations

from typing import Optional


def document_of(entity_id: str) -> str:
    """The source-document id embedded in a chunk/span/unit id (`<source_doc_id>:<idx>:<hash>` -> the first,
    delimiter-safe segment). Empty in -> empty out."""
    from acumenwright.store.arcadedb import _doc_id_of

    return _doc_id_of(entity_id)


def decode_bbox(raw: Optional[str]) -> Optional[tuple]:
    """Decode the engine's best-effort bounding box (stored as a JSON `[l,t,r,b]` string) to a `(l, t, r, b)` tuple,
    or None. The single canonical decoder (retires the product seam's copy)."""
    from acumenwright.contracts.span import decode_bbox as _decode

    return _decode(raw)
