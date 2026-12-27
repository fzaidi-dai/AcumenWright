"""RI-3: what a person corrected is never overwritten or removed (`docs/specs/ontology-rules/reingest.md`, rule 8).
Live: the real parser, embedder and database. No model calls."""

from __future__ import annotations

from datetime import date

import pytest

from acumenwright.api import (EngineConfig, KgEdge, KgNode, StoreConfig, correct_record, corrections, kg_count, kg_edges,
                            kg_read, kg_write, remove_document, temporary_workspace, undo_correction)
from acumenwright.ingestion.corrections import Corrections
from tests.ingestion import test_reingest_live
from tests.ingestion.test_reingest_live import PACK, _Lab
from tests.ingestion.test_shared_and_removed_live import _before

pytestmark = [pytest.mark.store, pytest.mark.parse, pytest.mark.embed]
lab = test_reingest_live.lab


def _reading(name, **values):
    return KgNode("Reading", "reading_id", {"reading_id": name, **values})


def _corrected(doc):
    return {(k["type"], k["key"]): k for k in doc.kept if "a person corrected" in k["reason"]}


def test_a_correction_is_stored_with_who_and_when_and_survives_a_re_ingest(lab):
    lab.ingest(sheet=["The reading r1 is 410 N of S-1."])
    correct_record(lab.ws, _reading("r1", value=412.0), by="lab lead", note="read off the gauge")
    assert lab.readings() == {"r1": (412.0, "N")}
    (c,) = corrections(lab.ws)
    assert (c.type, c.key, c.property, c.value, c.by, c.note) == ("Reading", "r1", "value", 412.0, "lab lead",
                                                                 "read off the gauge")
    assert c.at.startswith("20") and c.before == 410.0
    doc = lab.ingest(sheet=["The reading r1 is 415 kN of S-1."])["sheet"]
    assert lab.readings() == {"r1": (412.0, "kN")}  # what was not corrected follows the document
    entry = _corrected(doc)["Reading", "r1"]
    assert entry["properties"] == ["value"] and entry["document_says"] == {"value": 415.0}
    assert corrections(lab.ws)[0].documents == {"sheet": 415.0} and doc.removed_passages > 0
    doc = lab.ingest(sheet=["The reading r1 is 412 kN of S-1."])["sheet"]  # now the document agrees
    assert _corrected(doc) == {} and lab.readings() == {"r1": (412.0, "kN")}


def test_a_corrected_record_the_document_drops_stays_whole(lab):
    lab.ingest(sheet=["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N of S-1."])
    correct_record(lab.ws, _reading("r1", value=412.0), by="lab lead")
    for _ in "12":  # and again at the next ingest
        doc = lab.ingest(sheet=["The reading r2 is 300 N."])["sheet"]
        assert lab.readings() == {"r1": (412.0, "N"), "r2": (300.0, "N")}
        assert lab.links() == {("r1", "S-1")} and lab.samples() == {"S-1"}
        assert {("Reading", "r1"), ("OF_SAMPLE", "r1 -> S-1"), ("Sample", "S-1")} <= set(_corrected(doc))
        assert "410" not in lab.text("sheet")
    assert kg_read(lab.ws, "Reading", where={"reading_id": "r1"}, fields=["span_id"])[0]["span_id"] is None


def test_removing_the_document_leaves_the_correction(lab):
    lab.ingest(sheet=["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N."])
    correct_record(lab.ws, _reading("r1", value=412.0), by="lab lead")
    report = remove_document(lab.ws, "sheet")
    assert lab.readings() == {"r1": (412.0, "N")} and ("Reading", "r1") in _corrected(report)
    undo_correction(lab.ws, _reading("r1"))  # nothing says it any more
    assert lab.readings() == {} and lab.samples() == set() and not kg_count(lab.ws, "GivenRecord")


def test_undoing_gives_the_value_back_to_the_documents(lab):
    lab.ingest(a=["The reading r1 is 410 kN."])
    correct_record(lab.ws, _reading("r1", value=412.0, unit="lbf"), by="lab lead")
    lab.ingest(b=["The reading r1 is 411 N."])
    assert lab.readings() == {"r1": (412.0, "lbf")}
    undo_correction(lab.ws, _reading("r1", value=None))
    assert lab.readings() == {"r1": (411.0, "lbf")} and [c.property for c in corrections(lab.ws)] == ["unit"]
    undo_correction(lab.ws, _reading("r1"))
    assert lab.readings() == {"r1": (411.0, "N")} and corrections(lab.ws) == []
    lab.ingest(b=["The reading r3 is 1 N."])  # and the lists still know what each document said
    assert lab.readings()["r1"] == (410.0, "kN")
    with pytest.raises(ValueError, match="no correction"):
        undo_correction(lab.ws, _reading("r1"))


def test_undoing_on_a_dropped_record_removes_it_and_what_stayed_for_it(lab):
    lab.ingest(sheet=["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N."])
    correct_record(lab.ws, _reading("r1", value=412.0), by="lab lead")
    lab.ingest(sheet=["The reading r2 is 300 N."])
    undo_correction(lab.ws, _reading("r1"))
    assert set(lab.readings()) == {"r2"}
    lab.ingest(sheet=["The reading r2 is 300 N."])
    assert lab.samples() == set()


def test_correcting_again_keeps_the_first_value_and_the_last_person(lab):
    lab.ingest(sheet=["The reading r1 is 410 N."])
    correct_record(lab.ws, _reading("r1", value=412.0), by="first")
    correct_record(lab.ws, _reading("r1", value=413.0), by="second")
    (c,) = corrections(lab.ws, "Reading", "r1")
    assert (c.value, c.by, c.before) == (413.0, "second", 410.0) and corrections(lab.ws, "Reading", "r2") == []


def test_a_value_that_should_not_be_there_stays_away(lab):
    lab.ingest(sheet=["The reading r1 is 410 N."])
    correct_record(lab.ws, _reading("r1", unit=None), by="lab lead")
    doc = lab.ingest(sheet=["The reading r1 is 411 kN."])["sheet"]
    assert lab.readings() == {"r1": (411.0, None)} and _corrected(doc)["Reading", "r1"]["document_says"] == {"unit": "kN"}


def test_a_link_can_be_corrected(lab):
    lab.ingest(sheet=["The reading r1 is 410 N of S-1."])
    link = KgEdge("OF_SAMPLE", "Reading", "reading_id", "r1", "Sample", "sample_id", "S-1", {"note": "left side"})
    correct_record(lab.ws, link, by="lab lead")
    doc = lab.ingest(sheet=["The reading r1 is 410 N."])["sheet"]
    assert lab.links() == {("r1", "S-1")} and lab.samples() == {"S-1"} and ("OF_SAMPLE", "r1 -> S-1") in _corrected(doc)
    assert [e["note"] for e in kg_edges(lab.ws, edge_type="OF_SAMPLE", select={"note": "note"})] == ["left side"]
    undo_correction(lab.ws, link)
    assert lab.links() == set()


def test_a_corrected_value_is_what_the_rules_check(lab, tmp_path):
    pack = tmp_path / "ruled.ttl"
    pack.write_text(PACK + """ex:V a sh:NodeShape ; sh:targetClass ex:R ;
        sh:property [ sh:path ex:value ; sh:maxInclusive 500.0 ; sh:message "a reading is at most 500" ] .""")
    with temporary_workspace(EngineConfig(store=StoreConfig.from_env(), pack=str(pack)), prefix="ri3r") as ws:
        ruled = _Lab(ws, tmp_path)
        ruled.ingest(sheet=["The reading r1 is 410 N."])
        correct_record(ws, _reading("r1", value=412.0), by="lab lead")
        doc = ruled.ingest(sheet=["The reading r1 is 4100 kN."])["sheet"]
        assert doc.rule_breaches == [] and ruled.readings() == {"r1": (412.0, "kN")}
        assert corrections(ws)[0].documents == {"sheet": 4100.0}
        with pytest.raises(ValueError, match="a reading is at most 500"):
            correct_record(ws, _reading("r1", value=900.0), by="lab lead")
        assert ruled.readings() == {"r1": (412.0, "kN")} and corrections(ws)[0].value == 412.0
        pack.write_text(pack.read_text().replace("500", "400"))  # a rule that came later: the record stays, reported
        doc = ruled.ingest(sheet=["The reading r1 is 390 N."])["sheet"]
        assert [b["key"] for b in doc.rule_breaches] == ["r1"] and ruled.readings()["r1"][0] == 412.0
        assert ("Reading", "r1") in _corrected(doc)


def test_a_corrected_link_keeps_the_record_a_rule_refuses(lab, tmp_path):
    pack = tmp_path / "ruled.ttl"
    pack.write_text(PACK + """ex:V a sh:NodeShape ; sh:targetClass ex:R ;
        sh:property [ sh:path ex:value ; sh:maxInclusive 500.0 ; sh:message "a reading is at most 500" ] .""")
    with temporary_workspace(EngineConfig(store=StoreConfig.from_env(), pack=str(pack)), prefix="ri3l") as ws:
        ruled = _Lab(ws, tmp_path)
        ruled.ingest(sheet=["The reading r1 is 410 N of S-1."])
        correct_record(ws, KgEdge("OF_SAMPLE", "Reading", "reading_id", "r1", "Sample", "sample_id", "S-1",
                                  {"note": "left side"}), by="lab lead")
        doc = ruled.ingest(sheet=["The reading r1 is 4100 N of S-1."])["sheet"]
        assert ruled.readings() == {"r1": (410.0, "N")} and ruled.links() == {("r1", "S-1")}
        assert {("Reading", "r1"), ("OF_SAMPLE", "r1 -> S-1")} <= set(_corrected(doc))


def test_a_correction_from_before_the_lists_is_kept_and_can_be_undone(lab):
    _before(lab, sheet=["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N."])
    correct_record(lab.ws, _reading("r1", value=412.0), by="lab lead")
    doc = lab.ingest(sheet=["The reading r2 is 300 N."])["sheet"]
    assert lab.readings()["r1"] == (412.0, "N") and lab.links() == {("r1", "S-1")}
    assert ("Reading", "r1") in _corrected(doc)
    undo_correction(lab.ws, _reading("r1"))
    assert set(lab.readings()) == {"r2"}


def test_undoing_a_correction_of_a_products_own_value_brings_it_back(lab):
    from acumenwright.api import kg_update

    lab.ingest(sheet=["The reading r1 is 410 N."])
    kg_update(lab.ws, "Reading", set={"note": "computed"}, where={"reading_id": "r1"})
    correct_record(lab.ws, _reading("r1", note="checked", unit="kN"), by="lab lead")
    lab.ingest(sheet=["The reading r1 is 411."])
    undo_correction(lab.ws, _reading("r1"))
    assert kg_read(lab.ws, "Reading", fields=["note", "unit", "value"])[0] == {"note": "computed", "unit": None, "value": 411.0}


def test_a_refused_record_checked_again_keeps_what_the_document_said(lab, tmp_path):
    """The second check, at the end of the run, sees the corrected value and must not take it for the document's."""
    pack = tmp_path / "ruled.ttl"
    pack.write_text(PACK + """ex:U a sh:NodeShape ; sh:targetClass ex:R ;
        sh:property [ sh:path ex:unit ; sh:minCount 1 ; sh:message "a reading has a unit" ] .""")
    with temporary_workspace(EngineConfig(store=StoreConfig.from_env(), pack=str(pack)), prefix="ri3a") as ws:
        ruled = _Lab(ws, tmp_path)
        ruled.ingest(sheet=["The reading r1 is 410 N."])
        correct_record(ws, _reading("r1", value=412.0), by="lab lead")
        ruled.ingest(sheet=["The reading r1 is 415."])
        assert corrections(ws)[0].documents == {"sheet": 415.0} and ruled.readings() == {"r1": (412.0, "N")}


@pytest.mark.parametrize("own_writer", [False, True])
def test_a_correction_made_while_the_document_is_read_is_kept(lab, monkeypatch, own_writer):
    """After the check has looked for corrections and before the write lands."""
    from acumenwright.ingestion.builder import IngestionStages

    async def writer(source_doc_id, extractions):
        kg_write(lab.ws, [n for e in extractions for n in e.nodes], [x for e in extractions for x in e.edges],
                 ensure_edges=True)

    lab.options = {"writer": writer} if own_writer else {}
    lab.ingest(sheet=["The reading r1 is 410 N."])
    write = IngestionStages.write

    async def overtaken(self, *args, **kwargs):
        if not corrections(lab.ws):
            correct_record(lab.ws, _reading("r1", value=412.0), by="lab lead")
        return await write(self, *args, **kwargs)

    monkeypatch.setattr(IngestionStages, "write", overtaken)
    lab.ingest(sheet=["The reading r1 is 415 N."])
    assert lab.readings() == {"r1": (412.0, "N")}
    assert corrections(lab.ws)[0].documents == {"sheet": 415.0}


def test_what_cannot_be_corrected_is_refused(lab):
    lab.ingest(sheet=["The reading r1 is 410 N."])
    for record, by, why in ((_reading("r9", value=1.0), "x", "no Reading 'r9'"), (_reading("r1"), "x", "no value"),
                            (_reading("r1", value=1.0), " ", "who"), (_reading("r1", valeu=1.0), "x", "valeu"),
                            (_reading("r1", span_id="other:0:h#0"), "x", "cites the passage"),
                            (KgNode("Document", "doc_id", {"doc_id": "sheet", "note": "x"}), "x", "the engine writes")):
        with pytest.raises(ValueError, match=why):
            correct_record(lab.ws, record, by=by)
    with pytest.raises(TypeError):
        correct_record(lab.ws, _reading("r1", note=date(2026, 1, 2)), by="x")
    assert corrections(lab.ws) == [] and lab.readings() == {"r1": (410.0, "N")}


def test_two_people_correcting_one_record_at_the_same_moment(lab, monkeypatch):
    """The second one's correction is made just before the first one's is recorded."""
    lab.ingest(sheet=["The reading r1 is 410 N."])
    write, late = Corrections._write, [("second", {"unit": "kN"}), ("second", {"value": 413.0})]

    def overtaken(self, rows):
        if late:
            by, values = late.pop()
            correct_record(lab.ws, _reading("r1", **values), by=by)
        write(self, rows)

    monkeypatch.setattr(Corrections, "_write", overtaken)
    correct_record(lab.ws, _reading("r1", value=412.0), by="first")
    assert {(c.property, c.value, c.by, c.before) for c in corrections(lab.ws)} == {
        ("value", 412.0, "first", 410.0), ("unit", "kN", "second", "N")}
    assert lab.readings() == {"r1": (412.0, "kN")}


def test_the_graph_holds_the_correction_that_was_recorded_last(lab, monkeypatch):
    """Another person corrects, or undoes, the same value after the first one's is recorded and before it is set."""
    lab.ingest(sheet=["The reading r1 is 410 N."])
    set_, late = Corrections._set, [lambda: correct_record(lab.ws, _reading("r1", value=413.0), by="second")]

    def overtaken(self, *args):
        if late:
            late.pop()()
        set_(self, *args)

    monkeypatch.setattr(Corrections, "_set", overtaken)
    correct_record(lab.ws, _reading("r1", value=412.0), by="first")
    assert lab.readings()["r1"][0] == corrections(lab.ws)[0].value == 413.0
    late.append(lambda: undo_correction(lab.ws, _reading("r1")))
    correct_record(lab.ws, _reading("r1", value=414.0), by="first")
    assert lab.readings()["r1"][0] == corrections(lab.ws)[0].value == 414.0
