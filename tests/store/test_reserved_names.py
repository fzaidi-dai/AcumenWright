"""PS-121: a pack may name its types, properties and links with words the database's SQL reserves (`Batch`, `Order`,
`from`), and a name that is not an identifier is refused by name before any statement is sent."""

import pytest

from acumenwright.api import EngineConfig, StoreConfig, temporary_workspace
from acumenwright.store.arcadedb import ArcadeDBStore
from acumenwright.store.seam import NOT_NULL, KgEdge, KgNode

PACK = """
@prefix eng: <https://acumenwright.local/ontology/engine#> .
@prefix : <https://example.org/reserved#> .
:B a eng:KgVertexType ; eng:vertexName "Batch" ; eng:uniqueIndexOn "case" ;
   eng:kgProperty "case:STRING", "end:DOUBLE", "select:STRING" .
:S a eng:KgVertexType ; eng:vertexName "Schema" ; eng:uniqueIndexOn "return" ; eng:kgProperty "return:STRING" .
:T a eng:KgStructuralEdge ; eng:edgeName "Trigger" ; eng:kgProperty "between:STRING" .
"""


@pytest.fixture
def pack(tmp_path):
    path = tmp_path / "pack.ttl"
    path.write_text(PACK, encoding="utf-8")
    return str(path)


@pytest.mark.store
def test_every_graph_call_takes_reserved_names(pack):
    with temporary_workspace(EngineConfig(store=StoreConfig.from_env(), pack=pack), prefix="ps121") as ws:
        store = ws._store
        nodes = [KgNode("Batch", "case", {"case": "b1", "end": 0.9523, "select": "x"}),
                 KgNode("Batch", "case", {"case": "b2", "end": 2.0}), KgNode("Schema", "return", {"return": "s1"})]
        link = KgEdge("Trigger", "Batch", "case", "b1", "Schema", "return", "s1", {"between": "first"})
        store.kg_write(nodes, [link])
        store.kg_write(nodes, [link], ensure_edges=True)
        store.kg_write([], [KgEdge(**{**vars(link), "props": {"between": "second"}})], ensure_edges=True)
        assert store.kg_ensure_edges([link]) == 0
        assert store.kg_ensure_edges([KgEdge(**{**vars(link), "from_key": "b2"})]) == 1

        assert store.kg_read("Batch", where={"end": 0.9523}, fields=["@rid", "case", "end"])[0]["case"] == "b1"
        assert [row["case"] for row in store.kg_read("Batch", order_by="end DESC, case")] == ["b2", "b1"]
        assert store.kg_read("Batch", distinct="select", where={"select": NOT_NULL}) == [{"select": "x"}]
        select = {"from": "c.case", "end": "v.return", "between": "e.between", "type": "v.@type"}
        assert store.kg_edges("Batch", where={"case": "b1"}, edge_type="Trigger", select=select) == [
            {"from": "b1", "end": "s1", "between": "first", "type": "Schema"}]
        assert len(store.kg_edges("Schema", where={"return": "s1"}, direction="in", edge_type="Trigger",
                                  select={"case": "v.case"})) == 2
        assert len(store.kg_edges(edge_type="Trigger", select={"case": "outV().case", "between": "between"})) == 2

        assert store.kg_update("Batch", set={"end": 3.0, "select": None}, where={"case": "b1"}) == 1
        assert store.kg_update("Batch", set={"end": 3.0, "select": None}, where={"case": "b1"}) == 0
        assert store.kg_delete("Trigger", where={"between": "first"}) == 2
        assert store.kg_delete("Batch", where={"case": "b1"}) == 1 and store.kg_count("Batch") == 1
        store.ensure_pack_schema(pack)  # again, over what is already there


@pytest.mark.parametrize("old, new", [("Batch", "Test Batch"), ("Trigger", "of-batch"), ("end:", "end`x:"),
                                      ('uniqueIndexOn "case"', 'uniqueIndexOn "the case"')])
def test_a_name_that_is_not_an_identifier_is_refused_by_name_before_anything_is_created(pack, old, new, tmp_path):
    bad = tmp_path / "bad.ttl"
    bad.write_text(PACK.replace(old, new), encoding="utf-8")
    store, sent = ArcadeDBStore.__new__(ArcadeDBStore), []
    store._command, store._query = sent.append, lambda sql: []
    with pytest.raises(ValueError, match="must be an identifier"):
        store.ensure_pack_schema(str(bad))
    assert sent == []
