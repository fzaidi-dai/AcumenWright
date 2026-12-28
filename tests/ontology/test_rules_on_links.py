"""RC-1: rules on a link's own values. A link type lists its properties, so a rule that misspells one is refused."""

from __future__ import annotations

import pytest

from acumenwright.api import KgEdge, KgNode
from tests.ontology.test_rules import MUST_NAME_A_BATCH, TYPES, _batch, _result, _rules

LINK = """
ex:SupplierNode a eng:KgVertexType ; eng:vertexName "Supplier" ;
    eng:kgProperty "supplier_id:STRING", "country:STRING" ; eng:uniqueIndexOn "supplier_id" .
ex:SuppliedBy a eng:KgStructuralEdge ; eng:edgeName "SUPPLIED_BY" ; eng:declares ex:Supply ;
    eng:kgProperty "delivery_date:STRING", "tonnes:DOUBLE", "confidence:STRING" .
"""
NEEDS_A_DATE = """ex:SupplyRule a sh:NodeShape ; sh:targetClass ex:SuppliedBy ;
    sh:property [ sh:path ex:delivery_date ; sh:minCount 1 ; sh:message "a delivery has a date" ] ."""


def _supplied(batch, supplier="S-1", to_type="Supplier", **props):
    return KgEdge("SUPPLIED_BY", "Batch", "batch_id", batch, to_type, "supplier_id", supplier, props)


def _supplier():
    return KgNode("Supplier", "supplier_id", {"supplier_id": "S-1"})


def _link_rules(tmp_path, body):
    return _rules(tmp_path, body, types=TYPES + LINK)


def test_a_violation_leaves_only_the_link_out(tmp_path):
    nodes = [_batch("B-1"), _batch("B-2"), _supplier()]
    good, bad = _supplied("B-1", delivery_date="2026-03-01"), _supplied("B-2")
    checked = _link_rules(tmp_path, NEEDS_A_DATE).check(nodes, [good, bad])
    assert (checked.nodes, checked.edges) == (nodes, [good])
    [breach] = checked.breaches
    assert (breach.severity, breach.type, breach.key, breach.name, breach.message, breach.rule) == (
        "violation", "SUPPLIED_BY", "B-2 -> S-1", "delivery_date", "a delivery has a date",
        "https://example.org/lab#SupplyRule")


def test_a_record_that_requires_the_refused_link_goes_too(tmp_path):
    body = NEEDS_A_DATE + """ex:B a sh:NodeShape ; sh:targetClass ex:BatchNode ;
        sh:property [ sh:path ex:SUPPLIED_BY ; sh:minCount 1 ] ."""
    checked = _link_rules(tmp_path, body).check([_batch("B-2"), _supplier()], [_supplied("B-2")])
    assert (checked.nodes, checked.edges) == ([_supplier()], [])


@pytest.mark.parametrize("severity, confidence", [("Warning", "AMBIGUOUS"), ("Info", "EXTRACTED")])
def test_a_warning_marks_the_link_and_an_info_only_reports(tmp_path, severity, confidence):
    body = NEEDS_A_DATE.replace("sh:minCount 1 ;", f"sh:minCount 1 ; sh:severity sh:{severity} ;")
    given = _supplied("B-1", confidence="EXTRACTED")
    checked = _link_rules(tmp_path, body).check([_batch(), _supplier()], [given])
    assert [e.props["confidence"] for e in checked.edges] == [confidence]
    assert given.props["confidence"] == "EXTRACTED"
    assert [b.severity for b in checked.breaches] == [severity.lower()]


def test_a_warned_link_without_a_confidence_is_not_given_one(tmp_path):
    body = NEEDS_A_DATE.replace("sh:minCount 1 ;", "sh:minCount 1 ; sh:severity sh:Warning ;")
    assert _link_rules(tmp_path, body).check([], [_supplied("B-1")]).edges == [_supplied("B-1")]


def test_two_links_between_the_same_records_are_judged_apart(tmp_path):
    good, bad = _supplied("B-1", tonnes=5), _supplied("B-1", tonnes=-5)
    body = """ex:R a sh:NodeShape ; sh:targetClass ex:Supply ;
        sh:property [ sh:path ex:tonnes ; sh:minExclusive 0 ; sh:datatype xsd:double ] ."""
    assert _link_rules(tmp_path, body).check([], [good, bad]).edges == [good]


def test_a_rule_may_read_the_two_ends_of_a_link(tmp_path):
    body = """ex:R a sh:NodeShape ; sh:targetClass ex:SuppliedBy ;
        sh:property [ sh:path eng:from ; sh:class ex:BatchNode ] , [ sh:path eng:to ; sh:class ex:SupplierNode ] ."""
    right, wrong = _supplied("B-1"), _supplied("B-1", "B-9", to_type="Batch")
    assert _link_rules(tmp_path, body).check([], [right, wrong]).edges == [right]


def _reads(target, path):
    return f"ex:R a sh:NodeShape ; sh:targetClass {target} ; sh:property [ sh:path {path} ; sh:maxCount 1 ] ."


@pytest.mark.parametrize("body, wrong, owner", [
    (_reads("ex:SuppliedBy", "ex:delivery_dat"), "delivery_dat", "SUPPLIED_BY"),      # misspelt
    (_reads("ex:OfBatch", "ex:note"), "note", "OF_BATCH"),                            # a link type that lists nothing
    (_reads("ex:SuppliedBy", "ex:country"), "country", "SUPPLIED_BY"),                # another type's property
    (_reads("ex:ResultNode", "ex:country"), "country", "Result"),                     # the same, for a record
    (_reads("ex:ResultNode", "eng:to"), "to", "Result"),                              # a record has no ends
    (_reads("ex:SuppliedBy", "( eng:to ex:contry )"), "contry", "SUPPLIED_BY"),       # further along a path
    ("""ex:R a sh:NodeShape ; sh:targetClass ex:SuppliedBy ;
        sh:or ( [ sh:property [ sh:path ex:tons ; sh:minCount 1 ] ] ) .""", "tons", "SUPPLIED_BY"),
])
def test_a_rule_that_reads_a_name_its_type_does_not_list_is_refused(tmp_path, body, wrong, owner):
    with pytest.raises(ValueError, match=rf"'{wrong}'.*{owner}"):
        _link_rules(tmp_path, body)


def test_a_link_rule_may_go_on_to_the_record_at_the_other_end(tmp_path):
    body = """ex:R a sh:NodeShape ; sh:targetClass ex:SuppliedBy ;
        sh:property [ sh:path ( eng:to ex:country ) ; sh:minCount 1 ] ;
        sh:property [ sh:path eng:to ; sh:node [ sh:property [ sh:path ex:country ; sh:in ( "PK" ) ] ] ] ."""
    supplier = KgNode("Supplier", "supplier_id", {"supplier_id": "S-1", "country": "PK"})
    assert not _link_rules(tmp_path, body).check([supplier], [_supplied("B-1")]).breaches
    assert _link_rules(tmp_path, body).check([_supplier()], [_supplied("B-1")]).edges == []


def test_link_types_without_rules_need_no_list_of_properties(tmp_path):
    edge = KgEdge("OF_BATCH", "Result", "result_id", "r1", "Batch", "batch_id", "B-1", {"anything": 1})
    checked = _link_rules(tmp_path, MUST_NAME_A_BATCH).check([_result()], [edge])
    assert checked.edges == [edge] and not checked.breaches
