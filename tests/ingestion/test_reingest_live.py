"""RI-1: a document ingested again leaves nothing behind that it no longer holds (`docs/specs/ontology-rules/reingest.md`).
Live: the real parser, embedder and database. No model calls, the extractor is a rule."""

from __future__ import annotations

import asyncio

import pytest

from rag_wright.api import (EngineConfig, IngestSource, KgEdge, KgNode, StoreConfig, UnitExtraction, build_ingestion,
                            kg_count, kg_edges, kg_read, kg_write, span_positions, temporary_workspace)
from tests.ontology.test_rules import PREFIXES

pytestmark = [pytest.mark.store, pytest.mark.parse, pytest.mark.embed]
PACK = PREFIXES + """
ex:R a eng:KgVertexType ; eng:vertexName "Reading" ; eng:uniqueIndexOn "reading_id" ;
    eng:kgProperty "reading_id:STRING", "value:DOUBLE", "unit:STRING", "note:STRING", "span_id:STRING", "confidence:STRING" .
ex:S a eng:KgVertexType ; eng:vertexName "Sample" ; eng:uniqueIndexOn "sample_id" ;
    eng:kgProperty "sample_id:STRING", "span_id:STRING" .
ex:N a eng:KgVertexType ; eng:vertexName "Remark" ; eng:uniqueIndexOn "remark_id" ;
    eng:kgProperty "remark_id:STRING", "span_id:STRING" .
ex:OF a eng:KgStructuralEdge ; eng:edgeName "OF_SAMPLE" .
ex:AB a eng:KgStructuralEdge ; eng:edgeName "ABOUT" .
"""


async def _extract(unit, *, source_doc_id):
    """`The reading r1 is 410 N of S-1.` The unit and the sample may be left out."""
    out = UnitExtraction()
    if "unreadable" in unit.text:
        raise RuntimeError("the model did not answer")
    for line in unit.text.splitlines():
        words = line.rstrip(".").split()
        if words[:2] != ["The", "reading"]:
            continue
        name, value, rest = words[2], float(words[4]), words[5:]
        cite = {"span_id": unit.anchor.span_id, "confidence": "EXTRACTED"}
        sample = rest[rest.index("of") + 1] if "of" in rest else None
        unit_name = {"unit": rest[0]} if rest and rest[0] != "of" else {}
        out.nodes.append(KgNode("Reading", "reading_id", {"reading_id": name, "value": value, **unit_name, **cite}))
        if sample:
            out.nodes.append(KgNode("Sample", "sample_id", {"sample_id": sample, "span_id": cite["span_id"]}))
            out.edges.append(KgEdge("OF_SAMPLE", "Reading", "reading_id", name, "Sample", "sample_id", sample, {}))
    return out


class _Lab:
    """One workspace, and what is in it."""

    def __init__(self, ws, tmp_path, **options):
        self.ws, self.tmp, self.options, self.lines = ws, tmp_path, options, []

    def ingest(self, **documents):
        sources = []
        for doc_id, lines in documents.items():
            path = self.tmp / f"{doc_id}.md"
            path.write_text("\n\n".join(f"## About {line.split()[2]}\n\n{line}" for line in lines))
            sources.append(IngestSource(path=str(path), doc_id=doc_id))
        pipe = build_ingestion(_extract, progress=self.lines.append, **self.options)
        report = asyncio.run(pipe.aingest(self.ws, sources, cache_dir=self.tmp / "cache"))
        assert report.failed == 0, report
        return {d.doc_id: d for d in report.documents}

    def readings(self):
        return {r["reading_id"]: (r["value"], r["unit"]) for r in
                kg_read(self.ws, "Reading", fields=["reading_id", "value", "unit"])}

    def samples(self):
        return {r["sample_id"] for r in kg_read(self.ws, "Sample", fields=["sample_id"])}

    def links(self):
        return {(e["r"], e["s"]) for e in kg_edges(self.ws, edge_type="OF_SAMPLE", select={
            "r": "outV().reading_id", "s": "inV().sample_id"})}

    def text(self, doc_id):
        return " ".join(row["text"] for row in kg_read(self.ws, "Span", where={"document_id": doc_id}, fields=["text"]))


@pytest.fixture
def lab(tmp_path):
    pack = tmp_path / "pack.ttl"
    pack.write_text(PACK)
    config = EngineConfig(store=StoreConfig.from_env(), pack=str(pack))
    with temporary_workspace(config, prefix="ri1") as ws:
        yield _Lab(ws, tmp_path)


def test_what_the_new_version_does_not_hold_is_gone(lab):
    first = lab.ingest(sheet=["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N of S-2.",
                              "The reading r3 is 200 N of S-1."])["sheet"]
    assert first.removed == [] and first.kept == [] and first.removed_passages == 0 and first.not_removed is None
    doc = lab.ingest(sheet=["The reading r1 is 415 N of S-1.", "The reading r3 is 200 of S-3."])["sheet"]
    print(doc.removed, doc.removed_passages, lab.lines[-3:])
    assert lab.readings() == {"r1": (415.0, "N"), "r3": (200.0, None)}  # r2 went, and r3's unit
    assert lab.links() == {("r1", "S-1"), ("r3", "S-3")} and lab.samples() == {"S-1", "S-3"}
    assert "300" not in lab.text("sheet") and "410" not in lab.text("sheet") and "415" in lab.text("sheet")
    assert {(r["type"], r["key"], tuple(r.get("properties", ()))) for r in doc.removed} == {
        ("Reading", "r2", ()), ("Sample", "S-2", ()), ("OF_SAMPLE", "r2 -> S-2", ()), ("OF_SAMPLE", "r3 -> S-1", ()),
        ("Reading", "r3", ("unit",))}
    assert doc.removed_passages > 0 and doc.kept == []


def test_the_same_document_again_removes_nothing(lab):
    lines = ["The reading r1 is 410 N of S-1."]
    lab.ingest(sheet=lines)
    spans = len(span_positions(lab.ws, "sheet"))
    doc = lab.ingest(sheet=lines)["sheet"]
    assert (doc.removed, doc.kept, doc.removed_passages, doc.not_removed) == ([], [], 0, None)
    assert len(span_positions(lab.ws, "sheet")) == spans and lab.readings() == {"r1": (410.0, "N")}
    assert kg_count(lab.ws, "GivenRecord") == 4  # the reading, its sample, their link and the list's own first line


@pytest.mark.parametrize("second, why", [
    (["The reading r1 is 410 N.", "This part is unreadable."], "1 passage could not be extracted"),
    ([], "no text")])
def test_an_incomplete_reading_removes_nothing_and_says_why(lab, second, why):
    lab.ingest(sheet=["The reading r1 is 410 N.", "The reading r2 is 300 N."])
    doc = lab.ingest(sheet=second)["sheet"]
    assert why in doc.not_removed and doc.removed == [] and doc.removed_passages == 0
    assert lab.readings() == {"r1": (410.0, "N"), "r2": (300.0, "N")} and "300" in lab.text("sheet")
    assert [line for line in lab.lines if "sheet" in line and why in line]
    doc = lab.ingest(sheet=["The reading r1 is 410 N."])["sheet"]  # the next complete reading clears up after both
    assert doc.not_removed is None and lab.readings() == {"r1": (410.0, "N")} and "300" not in lab.text("sheet")


def test_a_record_another_document_also_gave_stays(lab):
    lab.ingest(a=["The reading r1 is 410 N of S-1."], b=["The reading r2 is 300 N of S-1.", "The reading r1 is 411 N."])
    doc = lab.ingest(b=["The reading r3 is 5 N."])["b"]
    assert set(lab.readings()) == {"r1", "r3"} and lab.links() == {("r1", "S-1")} and lab.samples() == {"S-1"}
    assert {(k["type"], k["key"]) for k in doc.kept} == {("Reading", "r1"), ("Sample", "S-1")}
    assert all("another document" in k["reason"] for k in doc.kept)


def test_what_a_product_wrote_stays_and_is_reported_when_its_passage_goes(lab):
    lab.ingest(sheet=["The reading r1 is 410 N.", "The reading r2 is 300 N."])
    cited = kg_read(lab.ws, "Reading", where={"reading_id": "r2"}, fields=["span_id"])[0]["span_id"]
    kg_write(lab.ws, [KgNode("Remark", "remark_id", {"remark_id": "n1", "span_id": cited})])
    doc = lab.ingest(sheet=["The reading r1 is 410 N."])["sheet"]
    assert kg_count(lab.ws, "Remark") == 1 and set(lab.readings()) == {"r1"}
    assert [(k["type"], k["key"]) for k in doc.kept] == [("Remark", "n1")] and "passage" in doc.kept[0]["reason"]


def test_a_record_that_another_documents_record_links_to_stays(lab):
    """The other document's own list does not say it gave the sample: a product step linked to it."""
    lab.ingest(a=["The reading r1 is 410 N of S-1."], b=["The reading r2 is 300 N."])
    kg_write(lab.ws, [], [KgEdge("OF_SAMPLE", "Reading", "reading_id", "r2", "Sample", "sample_id", "S-1", {})])
    doc = lab.ingest(a=["The reading r9 is 1 N."])["a"]
    assert lab.samples() == {"S-1"} and set(lab.readings()) == {"r2", "r9"}
    assert [(k["type"], k["key"]) for k in doc.kept] == [("Sample", "S-1")]


def test_a_rule_does_not_count_what_this_version_dropped(lab, tmp_path):
    """The stored unit came from the old version of this same document, so it cannot satisfy the rule."""
    pack = tmp_path / "ruled.ttl"
    pack.write_text(PACK + """ex:U a sh:NodeShape ; sh:targetClass ex:R ;
        sh:property [ sh:path ex:unit ; sh:minCount 1 ; sh:message "a reading has a unit" ] .""")
    with temporary_workspace(EngineConfig(store=StoreConfig.from_env(), pack=str(pack)), prefix="ri1r") as ws:
        ruled = _Lab(ws, tmp_path)
        ruled.ingest(sheet=["The reading r1 is 410 N.", "The reading r2 is 300 N."])
        doc = ruled.ingest(sheet=["The reading r1 is 410.", "The reading r2 is 300 N."])["sheet"]
        assert [(b["key"], b["message"]) for b in doc.rule_breaches] == [("r1", "a reading has a unit")]
        assert ruled.readings() == {"r2": (300.0, "N")} and [r["key"] for r in doc.removed] == ["r1"]


def test_a_product_with_its_own_writer_chooses(lab):
    async def writer(source_doc_id, extractions):
        kg_write(lab.ws, [n for e in extractions for n in e.nodes], [x for e in extractions for x in e.edges],
                 ensure_edges=True)

    two, one = ["The reading r1 is 410 N.", "The reading r2 is 300 N."], ["The reading r1 is 410 N."]
    lab.options = {"writer": writer}
    lab.ingest(sheet=two)
    lab.ingest(sheet=one)
    assert set(lab.readings()) == {"r1", "r2"} and "300" in lab.text("sheet") and not kg_count(lab.ws, "GivenRecord")
    lab.options = {"writer": writer, "remove_outdated": True}
    lab.ingest(other=["The reading r3 is 1 N.", "The reading r4 is 2 N."])
    lab.ingest(other=["The reading r3 is 1 N."])
    assert set(lab.readings()) == {"r1", "r2", "r3"}


def test_an_embedded_file_taken_out_of_its_parent_goes_whole(lab, tmp_path):
    from tests.corpus._ooxml_fixtures import make_xlsx, packager
    from tests.ingestion.test_builder import _report_docx

    def book(*reports):
        path = make_xlsx(tmp_path / "book.xlsx", [["Lab", "Note"], ["x", "y"]], [
            (1, 1, f"oleObject{i}.bin", packager(f"{name}.docx", data)) for i, (name, data) in enumerate(reports, 1)])
        pipe = build_ingestion(_extract, progress=lab.lines.append)
        report = asyncio.run(pipe.aingest(lab.ws, [IngestSource(path=str(path), doc_id="book")],
                                          cache_dir=tmp_path / "cache"))
        assert report.failed == 0, report
        return report.documents[0]

    r1, r2 = (("one", _report_docx(tmp_path, "one.docx", "The reading r1 is 410 N.")),
              ("two", _report_docx(tmp_path, "two.docx", "The reading r2 is 300 N.")))
    assert len(book(r1, r2).children) == 2 and set(lab.readings()) == {"r1", "r2"}
    doc = book(r1)
    assert set(lab.readings()) == {"r1"} and len(doc.children) == 1
    assert {d["doc_id"] for d in kg_read(lab.ws, "Document", fields=["doc_id"])} == {"book", *doc.children}
    assert [r["type"] for r in doc.removed].count("Document") == 1
    assert not [s for s in kg_read(lab.ws, "Span", fields=["text"]) if "300" in s["text"]]


def test_clearing_a_field_is_an_update_that_counts_once(lab):
    from rag_wright.api import kg_update

    kg_write(lab.ws, [KgNode("Reading", "reading_id", {"reading_id": "r1", "unit": "N"})])
    assert [kg_update(lab.ws, "Reading", set={"unit": None}, where={"reading_id": "r1"}) for _ in "12"] == [1, 0]
    assert lab.readings() == {"r1": (None, None)}


def test_two_documents_that_drop_a_shared_record_in_one_run_remove_it(lab):
    lab.ingest(a=["The reading r1 is 410 N."], b=["The reading r1 is 410 N."])
    docs = lab.ingest(a=["The reading r2 is 1 N."], b=["The reading r3 is 2 N."])
    assert set(lab.readings()) == {"r2", "r3"} and [d.kept for d in docs.values()] == [[], []]
    assert [r["key"] for d in docs.values() for r in d.removed] == ["r1"]


def test_a_value_changed_since_the_document_was_read_stays(lab):
    from rag_wright.api import kg_update

    lab.ingest(sheet=["The reading r1 is 410 N."])
    kg_update(lab.ws, "Reading", set={"unit": "kN"}, where={"reading_id": "r1"})
    doc = lab.ingest(sheet=["The reading r1 is 410."])["sheet"]
    assert lab.readings() == {"r1": (410.0, "kN")} and doc.removed == []
    assert [(k["key"], k["properties"], "changed" in k["reason"]) for k in doc.kept] == [("r1", ["unit"], True)]


def test_a_products_record_linked_to_a_removed_one_is_reported(lab):
    lab.ingest(sheet=["The reading r1 is 410 N.", "The reading r2 is 300 N."])
    kg_write(lab.ws, [KgNode("Remark", "remark_id", {"remark_id": "n1"})],
             [KgEdge("ABOUT", "Remark", "remark_id", "n1", "Reading", "reading_id", "r2", {})])
    doc = lab.ingest(sheet=["The reading r1 is 410 N."])["sheet"]
    assert set(lab.readings()) == {"r1"} and kg_count(lab.ws, "Remark") == 1
    assert [(k["type"], k["key"], k["reason"]) for k in doc.kept] == [
        ("Remark", "n1", "a record it was linked to was removed")]


def test_what_is_held_for_another_document_goes_once_nothing_links_to_it(lab):
    from rag_wright.api import kg_delete

    test_a_record_that_another_documents_record_links_to_stays(lab)
    kg_delete(lab.ws, "OF_SAMPLE")
    doc = lab.ingest(a=["The reading r9 is 1 N."])["a"]
    assert lab.samples() == set() and [r["key"] for r in doc.removed] == ["S-1"] and doc.kept == []


def test_search_no_longer_finds_a_removed_passage(lab):
    from rag_wright.api import span_search

    lab.ingest(sheet=["The reading r1 is 410 N.", "The reading r2 is 300 N."])

    def found():
        return " ".join(h["text"] if isinstance(h, dict) else h.text for h in span_search(lab.ws, "reading r2 300 N"))

    assert "300" in found()
    lab.ingest(sheet=["The reading r1 is 410 N."])
    assert "300" not in found() and "410" in found()


def test_a_clean_up_that_fails_is_reported_and_the_next_one_finishes_it(lab, monkeypatch):
    lab.ingest(sheet=["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N of S-2."])
    delete, calls = type(lab.ws._store).kg_delete, []

    def failing(self, name, **selection):
        calls.append(name)
        if name == "Reading":
            raise RuntimeError("the store went away")
        return delete(self, name, **selection)

    monkeypatch.setattr(type(lab.ws._store), "kg_delete", failing)
    doc = lab.ingest(sheet=["The reading r1 is 410 N of S-1."])["sheet"]
    assert "OF_SAMPLE" in calls and "the store went away" in doc.not_removed and "r2" in lab.readings()
    monkeypatch.undo()
    doc = lab.ingest(sheet=["The reading r1 is 410 N of S-1."])["sheet"]
    assert set(lab.readings()) == {"r1"} and lab.samples() == {"S-1"} and doc.not_removed is None


def test_a_document_from_before_the_list_removes_nothing_and_says_so(lab):
    lab.options = {"remove_outdated": False}
    lab.ingest(sheet=["The reading r1 is 410 N.", "The reading r2 is 300 N."])
    lab.options = {}
    doc = lab.ingest(sheet=["The reading r1 is 410 N."])["sheet"]
    assert "before the engine listed" in doc.not_removed and set(lab.readings()) == {"r1", "r2"}


def test_a_run_that_stopped_resumes_and_still_cleans_up(lab, tmp_path):
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

    class Stopped(BaseException):
        pass

    lab.ingest(sheet=["The reading r1 is 410 N.", "The reading r2 is 300 N."])
    path, stops = tmp_path / "sheet.md", [True]
    path.write_text("## Part 0\n\nThe reading r1 is 410 N.")

    async def stopping(unit, *, source_doc_id):
        if stops:
            stops.clear()
            raise Stopped
        return await _extract(unit, source_doc_id=source_doc_id)

    pipe = build_ingestion(stopping, progress=lab.lines.append)
    saver = InMemorySaver(serde=JsonPlusSerializer(allowed_msgpack_modules=None))  # built-in values only

    def run():
        return asyncio.run(pipe.aingest(lab.ws, [IngestSource(path=str(path), doc_id="sheet")],
                                        cache_dir=tmp_path / "cache", checkpointer=saver, run_id="again"))

    with pytest.raises(Stopped):
        run()
    assert set(lab.readings()) == {"r1", "r2"}  # nothing is removed before the end
    (doc,) = run().documents
    assert set(lab.readings()) == {"r1"} and [r["key"] for r in doc.removed] == ["r2"]


def test_a_passage_that_only_moved_keeps_its_ontology_terms(lab):
    from rag_wright.api import kg_update

    second = "The reading r2 is 300 N."
    lab.ingest(sheet=["The reading r1 is 410 N.", second])
    (old,) = [s for s in kg_read(lab.ws, "Span", fields=["span_id", "text"]) if "300" in s["text"]]
    kg_update(lab.ws, "Span", set={"terms": '["ex:Tear"]'}, where={"span_id": old["span_id"]})
    lab.ingest(sheet=["The reading r1 is 410 N.", "A remark that moves what follows.", second])
    (new,) = [s for s in kg_read(lab.ws, "Span", fields=["span_id", "text", "terms"]) if "300" in s["text"]]
    print(old["span_id"], new)
    assert new["terms"] == '["ex:Tear"]'


def test_an_entity_graph_that_cites_a_removed_passage_is_reported(lab):
    from rag_wright.store.seam import GraphEdge, GraphNode

    lab.ingest(sheet=["The reading r1 is 410 N.", "The reading r2 is 300 N."])
    chunk = {"300" in s["text"]: s["span_id"].rsplit("#", 1)[0]
             for s in kg_read(lab.ws, "Span", fields=["span_id", "text"])}

    def node(name):
        return GraphNode(node_key=name, entity_id=name, name=name, entity_type="lab", confidence="EXTRACTED",
                         chunk_id=chunk[True])

    lab.ws._store.write_graph([node("lab-1"), node("lab-2")], [GraphEdge(
        source_key="lab-1", target_key="lab-2", relationship_type="near", confidence="EXTRACTED", chunk_id=chunk[True])])
    doc = lab.ingest(sheet=["The reading r1 is 415 N."])["sheet"]
    assert {(k["type"], k["key"]) for k in doc.kept} == {
        ("Entity", "lab-1"), ("Entity", "lab-2"), ("Relationship", "lab-1 -> lab-2")}
    assert kg_count(lab.ws, "Entity") == 2


def test_a_value_only_this_document_gave_leaves_a_shared_record(lab):
    lab.ingest(a=["The reading r1 is 410."], b=["The reading r1 is 410 N."])
    doc = lab.ingest(b=["The reading r3 is 5 N."])["b"]
    assert lab.readings()["r1"] == (410.0, None)
    assert [r for r in doc.removed if r["key"] == "r1"] == [{"type": "Reading", "key": "r1", "properties": ["unit"]}]


def test_two_files_with_one_document_id_do_not_remove_each_other(lab, tmp_path):
    sources = []
    for folder, line in (("a", "The reading r1 is 410 N."), ("b", "The reading r2 is 300 N.")):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "report.md").write_text(line)
        sources.append(str(tmp_path / folder / "report.md"))
    report = asyncio.run(build_ingestion(_extract, progress=lab.lines.append).aingest(
        lab.ws, sources, cache_dir=tmp_path / "cache"))
    assert set(lab.readings()) == {"r1", "r2"} and "more than one source" in report.documents[-1].not_removed


@pytest.mark.parametrize("starts", ["while reading", "before the clean-up"])
def test_a_run_removes_nothing_once_a_newer_reading_has_started(lab, monkeypatch, starts):
    from rag_wright.ingestion.given import GivenRecords

    lab.ingest(sheet=["The reading r1 is 410 N.", "The reading r2 is 300 N."])
    step, original = ("add", GivenRecords.add) if starts == "while reading" else ("taken_out", GivenRecords.taken_out)

    def overtaken(self, *args):
        self.open("sheet")
        return original(self, *args)

    monkeypatch.setattr(GivenRecords, step, overtaken)
    doc = lab.ingest(sheet=["The reading r1 is 410 N."])["sheet"]
    assert "newer reading" in doc.not_removed and set(lab.readings()) == {"r1", "r2"} and "300" in lab.text("sheet")
