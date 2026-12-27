"""KW-2 (D4): an ontology file may name the engine's vocabulary by its old address or its new one, with no end date. New
files are written with the new one."""
from __future__ import annotations

import pytest
from rdflib import Graph, URIRef

from acumenwright.ontology.pack_schema import load_kg_schema, read_pack
from acumenwright.ontology.rules import load_pack_rules
from acumenwright.store.seam import KgNode

OLD, NEW = "https://ragwright.local/ontology/engine#", "https://acumenwright.local/ontology/engine#"
PACK = """@prefix eng: <%s> .
@prefix ex: <https://example.org/lab#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
ex:R a eng:KgVertexType ; eng:vertexName "Result" ; eng:uniqueIndexOn "result_id" ;
    eng:kgProperty "result_id:STRING", "unit:STRING" .
ex:OB a eng:KgStructuralEdge ; eng:edgeName "OF_BATCH" .
ex:RR a sh:NodeShape ; sh:targetClass ex:R ; sh:property [ sh:path ex:unit ; sh:minCount 1 ] .
"""


@pytest.fixture(params=[OLD, NEW], ids=["old address", "new address"])
def pack(request, tmp_path):
    path = tmp_path / "pack.ttl"
    path.write_text(PACK % request.param, encoding="utf-8")
    return str(path)


def test_the_record_types_and_links_are_read(pack):
    (result,), links = load_kg_schema(pack)
    assert (result.name, result.unique_index, links) == ("Result", "result_id", {"OF_BATCH"})


def test_the_rules_are_applied(pack):
    rules = load_pack_rules(pack)
    assert not rules.unused
    checked = rules.check([KgNode("Result", "result_id", {"result_id": "r1"})], [])
    assert [b.type for b in checked.breaches] == ["Result"]


def test_two_files_with_different_addresses_are_one_vocabulary(tmp_path):
    graph = Graph()
    for name, address in (("a", OLD), ("b", NEW)):
        read_pack(data=PACK.replace("ex:R ", f"ex:{name} ") % address, into=graph)
    assert len(set(graph.subjects(None, URIRef(NEW + "KgVertexType")))) == 2
    assert OLD not in graph.serialize(format="turtle")


def test_only_the_engines_own_address_is_changed():
    graph = read_pack(data=f'@prefix ex: <https://ragwright.local/ontology/other#> . ex:a ex:b "{OLD}x" .')
    assert [str(n) for n in next(iter(graph))] == [
        "https://ragwright.local/ontology/other#a", "https://ragwright.local/ontology/other#b", OLD + "x"]
