"""RC-2: a record is judged as it would be once written, with what the graph already holds of it and around it."""

from __future__ import annotations

import asyncio

import pytest

from acumenwright.api import (EngineConfig, KgEdge, KgNode, StoreConfig, UnitExtraction, check_records, kg_edges,
                            kg_write, temporary_workspace)
from acumenwright.pack_sdk import IngestionStages, SourceDocument
from acumenwright.ontology.rules import Stored, load_pack_rules
from acumenwright.ontology.rules_in_store import read_stored
from tests.ontology.test_rules import PREFIXES, VALUE_ABOVE_ZERO, _of, _result, _rules
from tests.ontology.test_rules_on_links import NEEDS_A_DATE, _link_rules, _supplied, _supplier

NEEDS_A_UNIT = """ex:U a sh:NodeShape ; sh:targetClass ex:ResultNode ;
    sh:property [ sh:path ex:unit ; sh:minCount 1 ] ."""
NEEDS_A_BATCH = """ex:B a sh:NodeShape ; sh:targetClass ex:ResultNode ;
    sh:property [ sh:path ex:OF_BATCH ; sh:minCount 1 ] ."""


def _cited(document, index=0):
    return f"{document}:{index}:abc#0"


def test_a_value_the_graph_already_holds_counts(tmp_path):
    rules, given = _rules(tmp_path, NEEDS_A_UNIT), KgNode("Result", "result_id", {"result_id": "r1", "value": 5.0})
    assert rules.check([given]).nodes == []
    assert rules.check([given], stored=Stored({("Result", "r1"): {"unit": "N"}})).nodes == [given]


def test_a_value_given_as_none_clears_the_stored_one(tmp_path):
    given = KgNode("Result", "result_id", {"result_id": "r1", "unit": None})
    assert _rules(tmp_path, NEEDS_A_UNIT).check([given], stored=Stored({("Result", "r1"): {"unit": "N"}})).nodes == []


def test_a_link_the_graph_already_holds_counts(tmp_path):
    rules = _rules(tmp_path, NEEDS_A_BATCH)
    assert rules.check([_result()]).nodes == []
    assert rules.check([_result()], stored=Stored({("Batch", "B-1"): {}}, [_of("r1", "B-1")])).nodes == [_result()]


def test_a_stored_record_is_read_and_never_judged(tmp_path):
    checked = _rules(tmp_path, VALUE_ABOVE_ZERO).check([_result()], stored=Stored({("Result", "r9"): {"value": -1.0}}))
    assert checked.breaches == []


@pytest.mark.parametrize("document, old", [("doc", [("Result", "result_id", "r1")]), ("doc2", []), ("do", [])])
def test_the_older_copy_is_named_only_when_this_document_gave_it(tmp_path, document, old):
    stored = Stored({("Result", "r1"): {"value": 5.0, "span_id": _cited("doc")}})
    checked = _rules(tmp_path, VALUE_ABOVE_ZERO).check_groups([([_result(value=-1.0)], [])], stored=stored,
                                                              document=document)
    assert checked.groups == [([], [])] and checked.old_records == old


@pytest.mark.parametrize("cited, from_batch, from_supplier, removed", [
    ("doc", None, None, True), ("other", "doc", None, False),   # its own citation decides
    (None, "doc", None, True), (None, "other", None, False),    # else what it links
    (None, "doc", "other", False), (None, None, None, False)])  # unsure whose it is: it stays
def test_an_older_link_is_named_only_when_this_document_gave_it(tmp_path, cited, from_batch, from_supplier, removed):
    def span(document):
        return {"span_id": _cited(document)} if document else {}

    stored = Stored({("Batch", "B-1"): span(from_batch), ("Supplier", "S-1"): span(from_supplier)},
                    [_supplied("B-1", **span(cited))])
    checked = _link_rules(tmp_path, NEEDS_A_DATE).check_groups([([_supplier()], [_supplied("B-1")])], stored=stored,
                                                               document="doc")
    assert checked.groups == [([_supplier()], [])]
    assert bool(checked.old_links) is removed


def test_names_the_pack_does_not_list_are_named_once_per_type(tmp_path):
    nodes = [_result("a", valeu=1), _result("b", valeu=2, unti="N")]
    checked = _link_rules(tmp_path, "").check(nodes, [_supplied("B-1", tons=3), _of("a", "B-1")])
    assert checked.undeclared == {"Result": ["unti", "valeu"], "SUPPLIED_BY": ["tons"]}
    assert checked.nodes == nodes


@pytest.mark.parametrize("path, hops, links", [
    ("ex:value", 0, set()),
    ("ex:OF_BATCH", 1, {("OF_BATCH", "out")}),
    ("[ sh:inversePath ex:OF_BATCH ]", 1, {("OF_BATCH", "in")}),
    ("( ex:OF_BATCH ex:SUPPLIED_BY ex:country )", 2, {("OF_BATCH", "out"), ("SUPPLIED_BY", "out")}),
    ("[ sh:zeroOrMorePath ex:OF_BATCH ]", float("inf"), {("OF_BATCH", "out")})])
def test_only_what_the_rules_can_reach_is_read(tmp_path, path, hops, links):
    rules = _link_rules(tmp_path, f"""ex:R a sh:NodeShape ; sh:targetClass ex:ResultNode ;
        sh:property [ sh:path {path} ; sh:maxCount 9 ] .""")
    assert (rules.hops, rules.links_read) == (hops, links)


def test_a_pack_without_rules_reads_nothing(tmp_path):
    assert read_stored(None, _rules(tmp_path, ""), [_result()], []) == Stored()


@pytest.mark.store
def test_live_a_rule_reads_records_and_links_already_in_the_graph(tmp_path):
    pack = tmp_path / "pack.ttl"
    pack.write_text(PREFIXES + """
ex:R a eng:KgVertexType ; eng:vertexName "Result" ; eng:uniqueIndexOn "result_id" ;
    eng:kgProperty "result_id:STRING", "value:DOUBLE", "unit:STRING", "span_id:STRING", "confidence:STRING" .
ex:L a eng:KgVertexType ; eng:vertexName "LabBatch" ; eng:uniqueIndexOn "batch_no" ;
    eng:kgProperty "batch_no:INTEGER" .
ex:S a eng:KgVertexType ; eng:vertexName "Supplier" ; eng:uniqueIndexOn "supplier_id" ;
    eng:kgProperty "supplier_id:STRING", "country:STRING" .
ex:OB a eng:KgStructuralEdge ; eng:edgeName "OF_BATCH" .
ex:SB a eng:KgStructuralEdge ; eng:edgeName "SUPPLIED_BY" ; eng:kgProperty "delivery_date:STRING", "tonnes:DOUBLE" .
ex:RR a sh:NodeShape ; sh:targetClass ex:R ; sh:property [ sh:path ex:unit ; sh:minCount 1 ] ,
    [ sh:path ( ex:OF_BATCH ex:SUPPLIED_BY ex:country ) ; sh:minCount 1 ; sh:message "a country is known" ] .
ex:LR a sh:NodeShape ; sh:targetClass ex:L ;
    sh:property [ sh:path [ sh:inversePath ex:OF_BATCH ] ; sh:maxCount 2 ; sh:message "at most two results" ] .
ex:SR a sh:NodeShape ; sh:targetClass ex:SB ; sh:property [ sh:path ex:delivery_date ; sh:minCount 1 ] .
""", encoding="utf-8")

    def of(result):
        return KgEdge("OF_BATCH", "Result", "result_id", result, "LabBatch", "batch_no", 7, {})

    def supplied(**props):
        return KgEdge("SUPPLIED_BY", "LabBatch", "batch_no", 7, "Supplier", "supplier_id", "S-1", props)

    batch = KgNode("LabBatch", "batch_no", {"batch_no": 7})
    with temporary_workspace(EngineConfig(store=StoreConfig.from_env(), pack=str(pack)), prefix="rc2rules") as ws:
        first = _result("r1")
        alone = check_records(ws, [first, batch], [of("r1")])
        assert [b.message for b in alone.breaches] == ["a country is known"]  # nothing is stored yet
        kg_write(ws, [batch, KgNode("Supplier", "supplier_id", {"supplier_id": "S-1", "country": "PK"})],
                 [supplied(delivery_date="2026-03-01")])
        checked = check_records(ws, [first, batch], [of("r1")])
        assert checked.nodes == [first, batch] and not checked.breaches  # the country is two links away, in the graph
        kg_write(ws, checked.nodes, checked.edges)

        partial = KgNode("Result", "result_id", {"result_id": "r1", "value": 6.0})
        assert check_records(ws, [partial]).nodes == [partial]  # its unit and its batch are already stored
        dated = supplied(tonnes=4.0)
        assert check_records(ws, [], [dated]).edges == [dated]  # and so is this link's date

        more = check_records(ws, [_result("r2"), _result("r3"), batch], [of("r2"), of("r3")])
        assert [(b.type, b.key, b.message) for b in more.breaches if b.type == "LabBatch"] == [
            ("LabBatch", "7", "at most two results")]  # with the stored one they are three

        stored = read_stored(ws._store, load_pack_rules(str(pack)), [], [dated])
        assert [link.props["delivery_date"] for link in stored.links if link.props] == ["2026-03-01"]

        # a refused link's older copy goes, and only that link
        stages = IngestionStages(ws._store, extractor=None, cache_dir=tmp_path, rules=load_pack_rules(str(pack)))
        kg_write(ws, [_result("r1", span_id=_cited("doc"))])
        doc = SourceDocument(source_doc_id="doc", text="")
        for owner, left in (("other", 1), ("doc", 0)):
            kg_write(ws, [], [supplied(span_id=_cited(owner))], ensure_edges=True)
            again = asyncio.run(stages.check(doc, [UnitExtraction(edges=[supplied(delivery_date=None)])]))
            removed, kept = asyncio.run(stages.remove_outdated(doc, again.outdated))
            assert len(removed) == 1 - left and not kept
            assert len(kg_edges(ws, edge_type="SUPPLIED_BY", select={"rid": "@rid"})) == left
        assert len(kg_edges(ws, edge_type="OF_BATCH", select={"rid": "@rid"})) == 1
