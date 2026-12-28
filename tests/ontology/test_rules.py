"""RC-1 (gap G10): records are checked against the pack's SHACL rules, and each rule's severity decides what happens."""

from __future__ import annotations

import pytest

from acumenwright.api import KgEdge, KgNode
from acumenwright.ontology.rules import load_pack_rules

PREFIXES = """
@prefix eng:  <https://acumenwright.local/ontology/engine#> .
@prefix ex:   <https://example.org/lab#> .
@prefix sh:   <http://www.w3.org/ns/shacl#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl:  <http://www.w3.org/2002/07/owl#> .
"""
TYPES = """
ex:ResultNode a eng:KgVertexType ; eng:vertexName "Result" ; eng:declares ex:TestResult ;
    eng:kgProperty "result_id:STRING", "value:DOUBLE", "unit:STRING", "grades:LIST", "span_id:STRING",
                   "confidence:STRING" ; eng:uniqueIndexOn "result_id" .
ex:BatchNode a eng:KgVertexType ; eng:vertexName "Batch" ;
    eng:kgProperty "batch_id:STRING", "name:STRING" ; eng:uniqueIndexOn "batch_id" .
ex:OfBatch a eng:KgStructuralEdge ; eng:edgeName "OF_BATCH" .
"""
VALUE_ABOVE_ZERO = """
ex:ValueRule a sh:NodeShape ; sh:targetClass ex:ResultNode ;
    sh:property [ sh:path ex:value ; sh:minExclusive 0 ; sh:message "a value is above zero" ] .
"""


def _rules(tmp_path, body, types=TYPES):
    pack = tmp_path / "pack.ttl"
    pack.write_text(PREFIXES + types + body, encoding="utf-8")
    return load_pack_rules(str(pack))


def _result(rid="r1", **props):
    return KgNode("Result", "result_id", {"result_id": rid, "value": 410.0, "unit": "N", "span_id": "s#0",
                                          "confidence": "EXTRACTED", **props})


def _batch(bid="B-1", **props):
    return KgNode("Batch", "batch_id", {"batch_id": bid, "name": bid, **props})


def _of(rid, bid, to_type="Batch", to_key="batch_id"):
    return KgEdge("OF_BATCH", "Result", "result_id", rid, to_type, to_key, bid, {})


def test_a_pack_without_rules_passes_records_through_untouched(tmp_path):
    nodes, edges = [_result(value=-1.0)], [_of("r1", "B-1")]
    checked = _rules(tmp_path, "").check(nodes, edges)
    assert (checked.nodes, checked.edges, checked.breaches) == (nodes, edges, [])


def test_a_violation_keeps_the_record_and_its_links_out_and_says_why(tmp_path):
    checked = _rules(tmp_path, VALUE_ABOVE_ZERO).check(
        [_result("good"), _result("bad", value=-5.0), _batch()], [_of("good", "B-1"), _of("bad", "B-1")])
    assert [n.props.get("result_id") for n in checked.nodes] == ["good", None]
    assert [e.from_key for e in checked.edges] == ["good"]
    [breach] = checked.breaches
    assert (breach.severity, breach.type, breach.key, breach.name, breach.value, breach.message) == (
        "violation", "Result", "bad", "value", "-5.0", "a value is above zero")
    assert breach.rule == "https://example.org/lab#ValueRule"


def test_a_missing_value_is_caught(tmp_path):
    body = """ex:R a sh:NodeShape ; sh:targetClass ex:ResultNode ; sh:property [ sh:path ex:unit ; sh:minCount 1 ] ."""
    checked = _rules(tmp_path, body).check([_result("none", unit=None), _result("ok")])
    assert [n.props["result_id"] for n in checked.nodes] == ["ok"]
    assert checked.breaches[0].name == "unit" and checked.breaches[0].value is None


def test_a_warning_marks_the_record_ambiguous_without_changing_the_callers(tmp_path):
    body = VALUE_ABOVE_ZERO.replace("sh:minExclusive 0 ;", "sh:minExclusive 0 ; sh:severity sh:Warning ;")
    given = _result("odd", value=-5.0)
    checked = _rules(tmp_path, body).check([given, _result("fine")])
    assert [n.props["confidence"] for n in checked.nodes] == ["AMBIGUOUS", "EXTRACTED"]
    assert given.props["confidence"] == "EXTRACTED"
    assert [b.severity for b in checked.breaches] == ["warning"]


def test_a_warning_does_not_give_a_confidence_to_a_record_that_has_none(tmp_path):
    body = """ex:B a sh:NodeShape ; sh:targetClass ex:BatchNode ; sh:severity sh:Warning ;
        sh:property [ sh:path ex:name ; sh:minLength 5 ; sh:severity sh:Warning ] ."""
    checked = _rules(tmp_path, body).check([_batch()])
    assert checked.nodes == [_batch()] and checked.breaches[0].severity == "warning"


def test_an_info_only_reports(tmp_path):
    body = VALUE_ABOVE_ZERO.replace("sh:minExclusive 0 ;", "sh:minExclusive 0 ; sh:severity sh:Info ;")
    checked = _rules(tmp_path, body).check([_result(value=-5.0)])
    assert checked.nodes == [_result(value=-5.0)] and [b.severity for b in checked.breaches] == ["info"]


def test_a_closed_set_of_values_and_a_list_valued_property(tmp_path):
    body = """ex:R a sh:NodeShape ; sh:targetClass ex:ResultNode ;
        sh:property [ sh:path ex:unit ; sh:in ( "N" "kN" ) ] ; sh:property [ sh:path ex:grades ; sh:maxCount 2 ] ."""
    checked = _rules(tmp_path, body).check(
        [_result("ok", grades=["a", "b"]), _result("unit", unit="lbs"), _result("many", grades=["a", "b", "c"])])
    assert [n.props["result_id"] for n in checked.nodes] == ["ok"]
    assert {(b.key, b.name) for b in checked.breaches} == {("unit", "unit"), ("many", "grades")}


def test_a_whole_number_in_a_double_property_meets_a_double_rule(tmp_path):
    body = """ex:R a sh:NodeShape ; sh:targetClass ex:ResultNode ;
        sh:property [ sh:path ex:value ; sh:datatype xsd:double ] ."""
    assert not _rules(tmp_path, body).check([_result(value=5)]).breaches


MUST_NAME_A_BATCH = """ex:R a sh:NodeShape ; sh:targetClass ex:ResultNode ;
    sh:property [ sh:path ex:OF_BATCH ; sh:minCount 1 ; sh:class ex:BatchNode ] ."""


def test_a_rule_reads_links_and_the_type_at_the_other_end(tmp_path):
    rules = _rules(tmp_path, MUST_NAME_A_BATCH)
    checked = rules.check([_result("linked"), _result("alone"), _result("wrong")],
                          [_of("linked", "already-stored"), _of("wrong", "r9", "Result", "result_id")])
    assert [n.props["result_id"] for n in checked.nodes] == ["linked"]
    assert [e.from_key for e in checked.edges] == ["linked"]


def test_a_record_that_needs_a_refused_one_is_refused_too(tmp_path):
    body = MUST_NAME_A_BATCH + """ex:B a sh:NodeShape ; sh:targetClass ex:BatchNode ;
        sh:property [ sh:path ex:name ; sh:minCount 1 ] ."""
    checked = _rules(tmp_path, body).check([_result(), _batch(name=None)], [_of("r1", "B-1")])
    assert (checked.nodes, checked.edges) == ([], [])
    assert {b.key for b in checked.breaches} == {"r1", "B-1"}


def test_two_parts_of_one_record_are_checked_as_the_record_the_store_will_hold(tmp_path):
    body = """ex:R a sh:NodeShape ; sh:targetClass ex:ResultNode ;
        sh:property [ sh:path ex:unit ; sh:minCount 1 ] ; sh:property [ sh:path ex:value ; sh:minCount 1 ] ."""
    parts = [KgNode("Result", "result_id", {"result_id": "r", "unit": "N"}),
             KgNode("Result", "result_id", {"result_id": "r", "value": 1.0})]
    assert not _rules(tmp_path, body).check(parts).breaches


@pytest.mark.parametrize("target", ["ex:TestResult", "ex:Measurement"])
def test_a_rule_may_target_the_ontologys_own_class_or_a_parent_of_it(tmp_path, target):
    body = "ex:TestResult rdfs:subClassOf ex:Measurement .\n" + VALUE_ABOVE_ZERO.replace("ex:ResultNode", target)
    assert _rules(tmp_path, body).check([_result(value=-1.0)]).breaches


def test_a_class_that_is_its_own_rule_applies(tmp_path):
    body = """ex:TestResult a owl:Class, sh:NodeShape ; sh:property [ sh:path ex:value ; sh:minExclusive 0 ] ."""
    assert _rules(tmp_path, body).check([_result(value=-1.0)]).breaches


def test_rules_for_other_classes_do_not_apply_and_are_listed(tmp_path, caplog):
    body = VALUE_ABOVE_ZERO.replace("ex:ResultNode", "ex:Rezult")
    rules = _rules(tmp_path, body)
    assert not rules.check([_result(value=-1.0)]).breaches
    assert rules.unused == ("https://example.org/lab#ValueRule",)
    assert "ValueRule" in caplog.text


@pytest.mark.parametrize("body, says", [
    (VALUE_ABOVE_ZERO.replace("ex:value", "ex:valeu"), "'valeu'.*Result"),
    ("""ex:S a sh:NodeShape ; sh:targetClass ex:ResultNode ; sh:sparql [ sh:select "SELECT $this WHERE {}" ] .""",
     "sparql"),
    ("""ex:M a sh:NodeShape ; sh:targetClass ex:ResultNode ; sh:property [ sh:path ex:value ; sh:minCount "x" ] .""",
     "cannot be read"),
])
def test_a_rule_that_cannot_work_is_refused_when_the_pack_is_read(tmp_path, body, says):
    with pytest.raises(ValueError, match=says):
        _rules(tmp_path, body)


def test_a_key_with_spaces_quotes_and_other_scripts_is_reported_as_given(tmp_path):
    key = 'B 12/"a" <x> ٣'
    assert _rules(tmp_path, VALUE_ABOVE_ZERO).check([_result(key, value=-1.0)]).breaches[0].key == key


def test_the_engines_own_records_and_the_order_of_the_rest_are_left_alone(tmp_path):
    nodes = [KgNode("Document", "doc_id", {"doc_id": "d"}), _batch(), _result()]
    assert _rules(tmp_path, VALUE_ABOVE_ZERO).check(nodes).nodes == nodes


def test_a_shape_named_by_another_is_read_too(tmp_path):
    body = """ex:R a sh:NodeShape ; sh:targetClass ex:ResultNode ; sh:node ex:HasUnit .
        ex:HasUnit sh:property [ sh:path ex:unit ; sh:minCount 1 ] ."""
    checked = _rules(tmp_path, body).check([_result("ok"), _result("none", unit=None)])
    assert [(b.key, b.rule) for b in checked.breaches] == [("none", "https://example.org/lab#R")]


def test_a_link_naming_a_refused_records_key_as_text_goes_too(tmp_path):
    bad = KgNode("Result", "result_id", {"result_id": 5, "value": -1.0})
    checked = _rules(tmp_path, VALUE_ABOVE_ZERO).check([bad, _batch()], [_of("5", "B-1")])
    assert checked.edges == [] and checked.breaches[0].key == "5"


def test_documents_checked_at_the_same_time_do_not_disturb_each_other(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    rules = _rules(tmp_path, VALUE_ABOVE_ZERO + MUST_NAME_A_BATCH)

    def one(i):
        nodes = [_result(f"{i}-{j}", value=float(j)) for j in range(30)]
        return [b.key for b in rules.check(nodes, [_of(n.props["result_id"], "B") for n in nodes]).breaches]

    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(one, range(80))) == [[f"{i}-0"] for i in range(80)]


def test_a_workspace_without_a_pack_checks_nothing():
    from types import SimpleNamespace

    from acumenwright.api import check_records

    nodes = [_result(value=-1.0)]
    assert check_records(SimpleNamespace(config=SimpleNamespace(pack=None)), nodes).nodes == nodes
