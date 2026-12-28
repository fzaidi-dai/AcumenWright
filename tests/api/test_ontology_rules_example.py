"""RC-3 (gap G10): `examples/ontology_rules.py` is a working product: its pack's rules keep wrong records out."""

from __future__ import annotations

import ast
import asyncio
from pathlib import Path

import pytest

import examples.ontology_rules as example
from acumenwright.api import Span, TableRow, Unit
from acumenwright.ontology.rules import load_pack_rules

COLUMNS = ["Test", "Batch", "Strength", "Unit", "Operator"]


def _breaches(*values):
    row = TableRow(table_ref="t", row_index=1, columns=COLUMNS, values=list(values))
    anchor = Span(span_id="s#0", parent_chunk_id="s", span_index=0, start=0, end=1, text="x")
    out = asyncio.run(example.extract(Unit(index=0, anchor=anchor, spans=[anchor], text="x", table_row=row),
                                      source_doc_id="sheet"))
    checked = load_pack_rules(str(example.PACK_TTL)).check(out.nodes, out.edges)
    return [(b.severity, b.name) for b in checked.breaches], [n.props.get("test_id") for n in checked.nodes]


@pytest.mark.parametrize("row, breach, written", [
    (("T-1", "B-1", "412", "N", "Aldo"), None, True),
    (("T-1", "B-1", "0", "N", "Aldo"), ("violation", "strength"), False),
    (("T-1", "B-1", "", "N", "Aldo"), ("violation", "strength"), False),
    (("T-1", "B-1", "412", "psi", "Aldo"), ("violation", "unit"), False),
    (("T-1", "", "412", "N", "Aldo"), ("violation", "OF_BATCH"), False),
    (("T-1", "B-1", "4120", "N", "Aldo"), ("warning", "strength"), True),
    (("T-1", "B-1", "412", "N", ""), ("info", "operator"), True),
])
def test_each_rule_of_the_pack_does_what_its_comment_says(row, breach, written):
    breaches, records = _breaches(*row)
    assert breaches == ([breach] if breach else []) and ("T-1" in records) is written


def test_it_reaches_the_engine_only_through_the_api():
    tree = ast.parse(Path(example.__file__).read_text(encoding="utf-8"))
    names = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and "acumenwright" in (n.module or "")}
    assert names == {"acumenwright.api"}


@pytest.mark.store
@pytest.mark.embed
@pytest.mark.parse
def test_it_keeps_the_wrong_records_out_and_takes_the_corrected_one_in():
    (first, before), (second, after), ws = asyncio.run(example.main(corpus="ragwright_test_ontology_rules"))
    try:
        assert {(b["severity"], b["key"]) for b in first.rule_breaches} == {
            ("violation", "T-302"), ("violation", "T-304"), ("violation", "T-306"), ("warning", "T-303"), ("info", "T-305")}
        assert {name: t["confidence"] for name, t in before.items()} == {
            "T-301": "EXTRACTED", "T-303": "AMBIGUOUS", "T-305": "EXTRACTED"}
        assert after["T-302"]["strength"] == 398.0 and set(after) == {*before, "T-302"}
        assert "T-302" not in {b["key"] for b in second.rule_breaches}
    finally:
        ws._store.drop()
