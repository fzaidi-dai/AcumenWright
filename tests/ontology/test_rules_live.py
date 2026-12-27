"""RC-1, live: a tool checks records with the workspace's rules, writes what may be written, and the graph holds only
that (a real ArcadeDB; no model)."""

from __future__ import annotations

import os

import pytest

from acumenwright.api import (EngineConfig, KgEdge, KgNode, StoreConfig, check_records, drop_workspace, kg_edges, kg_read,
                            kg_write, open_workspace)

PACK = """
@prefix eng: <https://acumenwright.local/ontology/engine#> .
@prefix ex:  <https://example.org/lab#> .
@prefix sh:  <http://www.w3.org/ns/shacl#> .
ex:Result a eng:KgVertexType ; eng:vertexName "Result" ; eng:uniqueIndexOn "result_id" ;
    eng:kgProperty "result_id:STRING", "value:DOUBLE", "unit:STRING", "confidence:STRING" .
ex:LabBatch a eng:KgVertexType ; eng:vertexName "LabBatch" ; eng:kgProperty "batch_id:STRING" ; eng:uniqueIndexOn "batch_id" .
ex:OF_BATCH a eng:KgStructuralEdge ; eng:edgeName "OF_BATCH" .
ex:Supplier a eng:KgVertexType ; eng:vertexName "Supplier" ; eng:kgProperty "supplier_id:STRING" ;
    eng:uniqueIndexOn "supplier_id" .
ex:SUPPLIED_BY a eng:KgStructuralEdge ; eng:edgeName "SUPPLIED_BY" ;
    eng:kgProperty "delivery_date:STRING", "confidence:STRING" .
ex:SupplyRule a sh:NodeShape ; sh:targetClass ex:SUPPLIED_BY ;
    sh:property [ sh:path ex:delivery_date ; sh:minCount 1 ; sh:message "a delivery has a date" ] ,
                [ sh:path ex:delivery_date ; sh:pattern "^[0-9]{4}-" ; sh:severity sh:Warning ; sh:message "an odd date" ] .
ex:ResultRule a sh:NodeShape ; sh:targetClass ex:Result ;
    sh:property [ sh:path ex:value ; sh:minExclusive 0 ; sh:message "a strength is above zero" ] ,
                [ sh:path ex:unit ; sh:in ( "N" "kN" ) ; sh:severity sh:Warning ; sh:message "an unusual unit" ] .
"""


def _config(pack: str | None) -> EngineConfig:
    return EngineConfig(store=StoreConfig(
        host=os.environ["ARCADEDB_HOST"], port=os.environ["ARCADEDB_PORT"], user=os.environ["ARCADEDB_USER"],
        password=os.environ["ARCADEDB_PASSWORD"], protocol=os.getenv("ARCADEDB_PROTOCOL", "http")), pack=pack)


def _result(rid: str, value: float, unit: str) -> KgNode:
    return KgNode("Result", "result_id", {"result_id": rid, "value": value, "unit": unit, "confidence": "EXTRACTED"})


@pytest.mark.store
def test_only_records_that_keep_the_rules_reach_the_graph(tmp_path):
    pack = tmp_path / "pack.ttl"
    pack.write_text(PACK, encoding="utf-8")
    config, corpus = _config(str(pack)), "ragwright_rules_live"
    ws = open_workspace(config, corpus=corpus, reset=True)
    try:
        nodes = [_result("good", 410.0, "N"), _result("bad", -5.0, "N"), _result("odd", 90.0, "lbf"),
                 KgNode("LabBatch", "batch_id", {"batch_id": "B-1"}),
                 *(KgNode("Supplier", "supplier_id", {"supplier_id": s}) for s in ("dated", "undated", "vague"))]
        edges = [KgEdge("OF_BATCH", "Result", "result_id", r, "LabBatch", "batch_id", "B-1", {}) for r in
                 ("good", "bad", "odd")]
        edges += [KgEdge("SUPPLIED_BY", "LabBatch", "batch_id", "B-1", "Supplier", "supplier_id", supplier, props)
                  for supplier, props in (("dated", {"delivery_date": "2026-03-01", "confidence": "EXTRACTED"}),
                                          ("undated", {"confidence": "EXTRACTED"}),
                                          ("vague", {"delivery_date": "last week", "confidence": "EXTRACTED"}))]
        checked = check_records(ws, nodes, edges)
        print([(b.severity, b.key, b.name, b.value, b.message) for b in checked.breaches])
        kg_write(ws, checked.nodes, checked.edges)

        stored = {r["result_id"]: r["confidence"] for r in kg_read(ws, "Result", fields=["result_id", "confidence"])}
        assert stored == {"good": "EXTRACTED", "odd": "AMBIGUOUS"}
        linked = kg_edges(ws, edge_type="OF_BATCH", select={"result": "outV().result_id", "made_from": "inV().batch_id"})
        assert {(e["result"], e["made_from"]) for e in linked} == {("good", "B-1"), ("odd", "B-1")}
        supplied = kg_edges(ws, edge_type="SUPPLIED_BY",
                            select={"supplier": "inV().supplier_id", "confidence": "confidence"})
        assert {(e["supplier"], e["confidence"]) for e in supplied} == {("dated", "EXTRACTED"), ("vague", "AMBIGUOUS")}
        assert len(kg_read(ws, "Supplier", fields=["supplier_id"])) == 3  # only the link was refused
        assert {(b.severity, b.key) for b in checked.breaches} == {
            ("violation", "bad"), ("warning", "odd"), ("violation", "B-1 -> undated"), ("warning", "B-1 -> vague")}
    finally:
        drop_workspace(config, corpus=corpus)
