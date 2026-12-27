"""RI-4: what a person rejected does not come back (`docs/specs/ontology-rules/reingest.md`, rule 8). Live: the real
parser, embedder and database. No model calls."""

from __future__ import annotations

import pytest

from acumenwright.api import (EngineConfig, KgEdge, KgNode, StoreConfig, correct_record, corrections, kg_edges, kg_read,
                            kg_update, kg_write, reject_record, rejections, remove_document, temporary_workspace,
                            undo_correction, undo_rejection)
from tests.ingestion import test_reingest_live
from tests.ingestion.test_corrections_live import _reading
from tests.ingestion.test_reingest_live import PACK, _Lab
from tests.ingestion.test_shared_and_removed_live import _before

pytestmark = [pytest.mark.store, pytest.mark.parse, pytest.mark.embed]
lab = test_reingest_live.lab


def _of(reading, sample, **values):
    return KgEdge("OF_SAMPLE", "Reading", "reading_id", reading, "Sample", "sample_id", sample, values)


def _sample(name, **values):
    return KgNode("Sample", "sample_id", {"sample_id": name, **values})


def _rejected(doc):
    return {(r["type"], r["key"]) for r in doc.rejected}


def test_a_rejected_record_stays_out_of_every_later_ingest(lab):
    lines = ["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N of S-1."]
    lab.ingest(sheet=lines)
    reject_record(lab.ws, _reading("r1"), by="lab lead", note="a page number, not a reading")
    assert set(lab.readings()) == {"r2"} and lab.links() == {("r2", "S-1")}
    (r,) = rejections(lab.ws)
    assert (r.type, r.key, r.by, r.note, r.values["value"], r.documents) == (
        "Reading", "r1", "lab lead", "a page number, not a reading", 410.0, ["sheet"]) and r.at.startswith("20")
    for again in (lines, ["The reading r1 is 415 kN of S-1.", lines[1]]):
        doc = lab.ingest(sheet=again)["sheet"]
        assert set(lab.readings()) == {"r2"} and lab.links() == {("r2", "S-1")} and lab.samples() == {"S-1"}
        assert _rejected(doc) == {("Reading", "r1"), ("OF_SAMPLE", "r1 -> S-1")}
        assert (doc.removed, doc.kept, doc.not_removed) == ([], [], None)
    assert rejections(lab.ws, "Reading", "r2") == [] and len(rejections(lab.ws, "Reading", "r1")) == 1


def test_undoing_brings_back_what_the_documents_say_now(lab):
    lab.ingest(sheet=["The reading r1 is 410 N of S-1."])
    reject_record(lab.ws, _reading("r1"), by="lab lead")
    lab.ingest(sheet=["The reading r1 is 415 kN of S-1."])
    assert undo_rejection(lab.ws, _reading("r1")) is True
    assert lab.readings() == {"r1": (415.0, "kN")} and lab.links() == {("r1", "S-1")} and rejections(lab.ws) == []
    span = kg_read(lab.ws, "Reading", fields=["span_id"])[0]["span_id"]
    assert "415" in kg_read(lab.ws, "Span", where={"span_id": span}, fields=["text"])[0]["text"]
    lab.ingest(sheet=["The reading r2 is 300 N."])  # and it follows its document again
    assert set(lab.readings()) == {"r2"}
    with pytest.raises(ValueError, match="no rejection"):
        undo_rejection(lab.ws, _reading("r1"))


def test_undoing_what_no_document_gives_any_more_brings_nothing_back(lab):
    lab.ingest(sheet=["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N."])
    reject_record(lab.ws, _reading("r1"), by="lab lead")
    doc = lab.ingest(sheet=["The reading r2 is 300 N."])["sheet"]
    assert doc.rejected == [] and ("Reading", "r1") not in {(k["type"], k["key"]) for k in doc.removed + doc.kept}
    assert undo_rejection(lab.ws, _reading("r1")) is False and set(lab.readings()) == {"r2"}


def test_a_link_a_person_moved_stays_moved(lab):
    """The reading belongs to S-2, whatever the sheet says."""
    lab.ingest(sheet=["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N of S-2."])
    kg_write(lab.ws, [], [_of("r1", "S-2", note="moved")], ensure_edges=True)
    reject_record(lab.ws, _of("r1", "S-1"), by="lab lead")
    doc = lab.ingest(sheet=["The reading r1 is 411 N of S-1.", "The reading r2 is 300 N of S-2."])["sheet"]
    assert lab.links() == {("r1", "S-2"), ("r2", "S-2")} and lab.readings()["r1"] == (411.0, "N")
    assert _rejected(doc) == {("OF_SAMPLE", "r1 -> S-1")} and lab.samples() == {"S-1", "S-2"}
    assert undo_rejection(lab.ws, _of("r1", "S-1")) and ("r1", "S-1") in lab.links()


def test_a_record_several_documents_give(lab):
    lab.ingest(a=["The reading r1 is 410 N of S-1."])
    lab.ingest(b=["The reading r1 is 411 N of S-1."])
    reject_record(lab.ws, _sample("S-1"), by="lab lead")
    assert lab.samples() == set() and lab.links() == set() and lab.readings() == {"r1": (411.0, "N")}
    doc = lab.ingest(b=["The reading r3 is 1 N of S-1."])["b"]
    assert _rejected(doc) == {("Sample", "S-1"), ("OF_SAMPLE", "r3 -> S-1")}
    assert "S-1" not in " ".join(k["key"] for k in doc.kept)  # nothing is said to have stayed
    assert rejections(lab.ws)[0].documents == ["a", "b"]
    remove_document(lab.ws, "b")
    assert undo_rejection(lab.ws, _sample("S-1"))
    assert lab.samples() == {"S-1"} and lab.links() == {("r1", "S-1")}


def test_a_document_whose_only_record_is_rejected_is_still_read_completely(lab):
    lab.ingest(sheet=["The reading r1 is 410 N."])
    reject_record(lab.ws, _reading("r1"), by="lab lead")
    doc = lab.ingest(sheet=["The reading r1 is 412 N."])["sheet"]
    assert doc.not_removed is None and doc.records == 0 and "410" not in lab.text("sheet")


def test_a_corrected_record_can_be_rejected_and_comes_back_corrected(lab):
    lab.ingest(sheet=["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N."])
    correct_record(lab.ws, _reading("r1", value=412.0, unit=None), by="first")
    reject_record(lab.ws, _reading("r1"), by="second")
    with pytest.raises(ValueError, match="rejected"):
        correct_record(lab.ws, _reading("r1", value=413.0), by="first")
    doc = lab.ingest(sheet=["The reading r1 is 415 kN of S-1.", "The reading r2 is 300 N."])["sheet"]
    assert doc.kept == [] and ("Reading", "r1") in _rejected(doc)
    undo_rejection(lab.ws, _reading("r1"))
    assert lab.readings()["r1"] == (412.0, None)
    undo_correction(lab.ws, _reading("r1"))
    assert lab.readings()["r1"] == (415.0, "kN")
    correct_record(lab.ws, _reading("r1", value=412.0), by="first")
    reject_record(lab.ws, _reading("r1"), by="second")
    lab.ingest(sheet=["The reading r2 is 300 N."])  # no document gives it now, so only the correction does
    assert undo_rejection(lab.ws, _reading("r1")) and lab.readings()["r1"] == (412.0, "kN")
    undo_correction(lab.ws, _reading("r1"))
    assert set(lab.readings()) == {"r2"} and corrections(lab.ws) == []


def test_a_corrected_link_comes_back_with_its_record(lab):
    lab.ingest(sheet=["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N."])
    correct_record(lab.ws, _of("r1", "S-1", note="left side"), by="first")
    correct_record(lab.ws, _reading("r1", value=412.0), by="first")
    reject_record(lab.ws, _reading("r1"), by="second")
    lab.ingest(sheet=["The reading r2 is 300 N of S-1."])
    assert undo_rejection(lab.ws, _reading("r1")) and lab.readings()["r1"] == (412.0, "N")
    notes = kg_edges(lab.ws, edge_type="OF_SAMPLE", select={"r": "outV().reading_id", "note": "note"})
    assert {(e["r"], e["note"]) for e in notes} == {("r1", "left side"), ("r2", None)}


def test_what_a_product_wrote_comes_back_as_it_was(lab):
    lab.ingest(sheet=["The reading r1 is 410 N of S-1."])
    kg_update(lab.ws, "Reading", set={"note": "computed"}, where={"reading_id": "r1"})
    span = kg_read(lab.ws, "Span", fields=["span_id"])[0]["span_id"]
    kg_write(lab.ws, [KgNode("Remark", "remark_id", {"remark_id": "m1"})], [
        KgEdge("ABOUT", "Remark", "remark_id", "m1", "Reading", "reading_id", "r1", {"note": "by hand"}),
        KgEdge("ABOUT", "Reading", "reading_id", "r1", "Span", "span_id", span, {})])

    def abouts():
        return sorted((e["a"] or e["b"], e["note"]) for e in kg_edges(lab.ws, edge_type="ABOUT", select={
            "a": "outV().remark_id", "b": "outV().reading_id", "note": "note"}))

    assert abouts() == [("m1", "by hand"), ("r1", None)]
    reject_record(lab.ws, _reading("r1"), by="lab lead")
    reject_record(lab.ws, KgNode("Remark", "remark_id", {"remark_id": "m1"}), by="lab lead")
    assert abouts() == []
    undo_rejection(lab.ws, _reading("r1"))  # its remark is still rejected, so that link waits for it
    assert abouts() == [("r1", None)] and lab.links() == {("r1", "S-1")}
    assert kg_read(lab.ws, "Reading", fields=["note", "value"])[0] == {"note": "computed", "value": 410.0}
    undo_rejection(lab.ws, KgNode("Remark", "remark_id", {"remark_id": "m1"}))
    assert abouts() == [("m1", "by hand"), ("r1", None)]


def test_a_document_from_before_the_lists(lab):
    _before(lab, sheet=["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N.", "The reading r3 is 200 N."])
    for name in ("r1", "r3"):
        reject_record(lab.ws, _reading(name), by="lab lead")
    assert undo_rejection(lab.ws, _reading("r3")) and lab.readings()["r3"] == (200.0, "N")
    reject_record(lab.ws, _reading("r3"), by="lab lead")
    lab.ingest(sheet=["The reading r2 is 300 N.", "The reading r3 is 201 of S-1."])
    assert set(lab.readings()) == {"r2"}
    assert undo_rejection(lab.ws, _reading("r1")) is False  # its document no longer gives it
    assert undo_rejection(lab.ws, _reading("r3")) and lab.readings() == {"r2": (300.0, "N"), "r3": (201.0, None)}


@pytest.mark.parametrize("lists", [False, True])
def test_a_product_with_its_own_writer(lab, lists):
    async def writer(source_doc_id, extractions):
        kg_write(lab.ws, [n for e in extractions for n in e.nodes], [x for e in extractions for x in e.edges],
                 ensure_edges=True)

    lab.options = {"writer": writer, "remove_outdated": lists}
    lab.ingest(sheet=["The reading r1 is 410 N of S-1."])
    reject_record(lab.ws, _reading("r1"), by="lab lead")
    doc = lab.ingest(sheet=["The reading r1 is 411 N of S-1."])["sheet"]
    assert lab.readings() == {} and ("Reading", "r1") in _rejected(doc)
    undo_rejection(lab.ws, _reading("r1"))
    assert lab.readings() == {"r1": (411.0 if lists else 410.0, "N")} and lab.links() == {("r1", "S-1")}


def test_a_record_rejected_while_its_document_is_read(lab, monkeypatch):
    from acumenwright.ingestion.builder import IngestionStages

    lab.ingest(sheet=["The reading r1 is 410 N of S-1."])
    write = IngestionStages.write

    async def overtaken(self, *args, **kwargs):
        reject_record(lab.ws, _reading("r1"), by="lab lead")
        return await write(self, *args, **kwargs)

    monkeypatch.setattr(IngestionStages, "write", overtaken)
    lab.ingest(sheet=["The reading r1 is 415 N of S-1."])
    assert lab.readings() == {} and lab.samples() == {"S-1"}


def test_the_rules_see_the_records_without_what_was_rejected_and_judge_what_comes_back(lab, tmp_path):
    pack = tmp_path / "ruled.ttl"
    pack.write_text(PACK + """ex:V a sh:NodeShape ; sh:targetClass ex:R ;
        sh:property [ sh:path ex:value ; sh:maxInclusive 500.0 ; sh:message "a reading is at most 500" ] .""")
    with temporary_workspace(EngineConfig(store=StoreConfig.from_env(), pack=str(pack)), prefix="ri4r") as ws:
        ruled = _Lab(ws, tmp_path)
        ruled.ingest(sheet=["The reading r1 is 410 N."])
        reject_record(ws, _reading("r1"), by="lab lead")
        doc = ruled.ingest(sheet=["The reading r1 is 4100 N."])["sheet"]
        assert doc.rule_breaches == [] and _rejected(doc) == {("Reading", "r1")}
        assert undo_rejection(ws, _reading("r1")) is False and ruled.readings() == {}
        ruled.ingest(sheet=["The reading r1 is 410 N."])  # it is no longer rejected, and keeps the rules now
        assert ruled.readings() == {"r1": (410.0, "N")}


def test_what_cannot_be_rejected_is_refused(lab):
    lab.ingest(sheet=["The reading r1 is 410 N of S-1."])
    for record, by, why in ((_reading("r9"), "x", "no Reading 'r9'"), (_reading("r1"), " ", "who"),
                            (_of("r1", "S-9"), "x", "no OF_SAMPLE"),
                            (KgNode("Document", "doc_id", {"doc_id": "sheet"}), "x", "the engine writes Document")):
        with pytest.raises(ValueError, match=why):
            reject_record(lab.ws, record, by=by)
    assert rejections(lab.ws) == [] and set(lab.readings()) == {"r1"}
    reject_record(lab.ws, _of("r1", "S-1"), by="x")
    reject_record(lab.ws, _sample("S-1"), by="x")
    with pytest.raises(ValueError, match="already rejected"):
        reject_record(lab.ws, _sample("S-1"), by="x")
    with pytest.raises(ValueError, match="S-1.*first"):
        undo_rejection(lab.ws, _of("r1", "S-1"))
    assert len(rejections(lab.ws)) == 2
