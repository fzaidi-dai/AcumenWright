"""RI-2: records several documents give, documents from before the lists, taking a whole document out, and the ontology
review queue (`docs/specs/ontology-rules/reingest.md`). Live: the real parser, embedder and database. No model calls."""

from __future__ import annotations

import asyncio

import pytest

from acumenwright.api import KgEdge, KgNode, kg_count, kg_read, kg_update, kg_write, remove_document, term_flags
from tests.ingestion import test_reingest_live

pytestmark = [pytest.mark.store, pytest.mark.parse, pytest.mark.embed]
lab = test_reingest_live.lab


def _cites(lab, name="Reading", key="reading_id"):
    return {r[key]: (r["span_id"] or "").split(":")[0] for r in kg_read(lab.ws, name, fields=[key, "span_id"])}


def _before(lab, **documents):
    """Ingest as the engine did before it kept lists."""
    lab.options = {"remove_outdated": False}
    lab.ingest(**documents)
    lab.options = {}


# --- a record several documents give ---

@pytest.mark.parametrize("first, second", [("a", "b"), ("b", "a")])
def test_a_shared_record_says_what_the_remaining_document_says(lab, first, second):
    lines = {"a": ["The reading r1 is 410 kN of S-1."], "b": ["The reading r1 is 411 N of S-1."]}
    lab.ingest(**{first: lines[first]})
    lab.ingest(**{second: lines[second]})
    doc = lab.ingest(b=["The reading r3 is 5 N."])["b"]
    assert lab.readings() == {"r1": (410.0, "kN"), "r3": (5.0, "N")} and lab.links() == {("r1", "S-1")}
    assert _cites(lab) == {"r1": "a", "r3": "b"} and _cites(lab, "Sample", "sample_id") == {"S-1": "a"}
    kept = {(k["type"], k["key"]): k for k in doc.kept}
    assert set(kept) >= {("Reading", "r1"), ("Sample", "S-1")} and kept["Reading", "r1"]["document"] == "a"
    assert set(kept["Reading", "r1"].get("properties", ())) == ({"value", "unit"} if second == "b" else set())
    cited = kg_read(lab.ws, "Reading", where={"reading_id": "r1"}, fields=["span_id"])[0]["span_id"]
    assert kg_count(lab.ws, "Span", where={"span_id": cited}) == 1  # a passage that is there
    assert not [line for line in lab.lines if "out of date" in line]


def test_a_value_the_document_no_longer_gives_goes_back_to_the_other_documents(lab):
    lab.ingest(a=["The reading r1 is 410 kN."])
    lab.ingest(b=["The reading r1 is 411 N."])
    lab.ingest(b=["The reading r1 is 412."])
    assert lab.readings() == {"r1": (412.0, "kN")} and _cites(lab) == {"r1": "b"}


def test_a_shared_value_changed_since_is_not_put_back(lab):
    lab.ingest(a=["The reading r1 is 410 kN."])
    lab.ingest(b=["The reading r1 is 411 N."])
    kg_update(lab.ws, "Reading", set={"value": 999.0}, where={"reading_id": "r1"})
    lab.ingest(b=["The reading r3 is 5 N."])
    assert lab.readings()["r1"] == (999.0, "kN") and _cites(lab)["r1"] == "a"


# --- documents from before the lists ---

def test_a_document_from_before_the_lists_is_cleaned_up_the_first_time(lab):
    _before(lab, sheet=["The reading r1 is 410 N of S-1.", "The reading r2 is 300 N of S-2."])
    doc = lab.ingest(sheet=["The reading r1 is 415 of S-3."])["sheet"]
    assert doc.not_removed is None and lab.samples() == {"S-3"} and lab.links() == {("r1", "S-3")}
    assert lab.readings() == {"r1": (415.0, "N")} and "300" not in lab.text("sheet")
    unsure = [k for k in doc.kept if k["key"] == "r1"]  # no list says who gave the unit, so it stays and is reported
    assert [k["properties"] for k in unsure] == [["unit"]] and "before the engine listed" in unsure[0]["reason"]
    doc = lab.ingest(sheet=["The reading r1 is 415 N."])["sheet"]  # from here on it has a list like any other
    assert lab.samples() == set() and lab.links() == set() and doc.kept == []


def test_an_incomplete_first_reading_leaves_it_for_the_next(lab):
    _before(lab, sheet=["The reading r1 is 410 N.", "The reading r2 is 300 N."])
    doc = lab.ingest(sheet=["The reading r1 is 410 N.", "This part is unreadable."])["sheet"]
    assert "could not be extracted" in doc.not_removed and set(lab.readings()) == {"r1", "r2"}
    doc = lab.ingest(sheet=["The reading r1 is 410 N."])["sheet"]
    assert doc.not_removed is None and set(lab.readings()) == {"r1"}


def test_what_a_product_wrote_before_the_lists_stays(lab):
    _before(lab, sheet=["The reading r1 is 410 N.", "The reading r2 is 300 N."])
    cited = kg_read(lab.ws, "Reading", where={"reading_id": "r2"}, fields=["span_id"])[0]["span_id"]
    kg_write(lab.ws, [KgNode("Remark", "remark_id", {"remark_id": "n1", "span_id": cited})])
    doc = lab.ingest(sheet=["The reading r1 is 410 N."])["sheet"]
    assert set(lab.readings()) == {"r1"} and kg_count(lab.ws, "Remark") == 1
    assert [(k["type"], k["key"]) for k in doc.kept] == [("Remark", "n1")]


@pytest.mark.parametrize("a_has_a_list", [True, False])
def test_a_record_linked_from_a_document_without_a_list_stays(lab, a_has_a_list):
    """`b` gave S-1 too, but only its link says so: S-1 cites `a`, which wrote it last."""
    _before(lab, b=["The reading r2 is 300 N of S-1."])
    (lab.ingest if a_has_a_list else lambda **d: _before(lab, **d))(a=["The reading r1 is 410 N of S-1."])
    doc = lab.ingest(a=["The reading r9 is 1 N of S-9."])["a"]
    assert lab.samples() == {"S-1", "S-9"} and lab.links() == {("r2", "S-1"), ("r9", "S-9")}
    assert ("Sample", "S-1") in {(k["type"], k["key"]) for k in doc.kept}
    lab.ingest(b=["The reading r2 is 300 N."])  # and it goes once `b` drops it as well
    lab.ingest(a=["The reading r9 is 1 N of S-9."])
    assert lab.samples() == {"S-9"}


def test_two_documents_from_before_the_lists_that_drop_a_record_in_one_run(lab):
    _before(lab, a=["The reading r1 is 410 N of S-1."], b=["The reading r2 is 300 N of S-1."])
    lab.ingest(a=["The reading r1 is 410 N of S-9."], b=["The reading r2 is 300 N."])
    assert lab.samples() == {"S-9"} and lab.links() == {("r1", "S-9")} and set(lab.readings()) == {"r1", "r2"}


def test_a_type_no_document_gives_any_more_stays_and_is_reported(lab):
    """No list says whether ingestion or the product's own code wrote the sample."""
    _before(lab, sheet=["The reading r1 is 410 N of S-1."])
    doc = lab.ingest(sheet=["The reading r1 is 410 N."])["sheet"]
    assert lab.samples() == {"S-1"} and ("Sample", "S-1") in {(k["type"], k["key"]) for k in doc.kept}


def test_a_cited_link_from_before_the_lists_goes(lab):
    _before(lab, b=["The reading r2 is 300 N."])
    lab.ingest(a=["The reading r1 is 410 N of S-1.", "The reading r3 is 1 N."])
    cited = kg_read(lab.ws, "Reading", where={"reading_id": "r2"}, fields=["span_id"])[0]["span_id"]
    kg_write(lab.ws, [], [KgEdge("OF_SAMPLE", "Reading", "reading_id", "r3", "Sample", "sample_id", "S-1",
                                 {"span_id": cited})])
    doc = lab.ingest(b=["The reading r2 is 301 N."])["b"]
    assert lab.links() == {("r1", "S-1")} and [r["key"] for r in doc.removed] == ["r3 -> S-1"]


@pytest.mark.parametrize("remove", ["the file from its parent", "the parent"])
def test_embedded_files_from_before_the_lists_go_whole(lab, tmp_path, remove):
    from acumenwright.api import IngestSource, build_ingestion
    from tests.corpus._ooxml_fixtures import make_xlsx, packager
    from tests.ingestion.test_builder import _report_docx

    def book(*embedded, **options):
        path = make_xlsx(tmp_path / "book.xlsx", [["Lab", "Note"], ["x", "y"]], list(embedded))
        asyncio.run(build_ingestion(test_reingest_live._extract, progress=lab.lines.append, **options).aingest(
            lab.ws, [IngestSource(path=str(path), doc_id="book")], cache_dir=tmp_path / "cache"))

    data = _report_docx(tmp_path, "one.docx", "The reading r1 is 410 N.")
    book((1, 1, "oleObject1.bin", packager("one.docx", data)), remove_outdated=False)
    lab.ingest(other=["The reading r9 is 1 N."])  # so a list says that ingestion writes readings
    assert set(lab.readings()) == {"r1", "r9"} and kg_count(lab.ws, "Document") == 3
    book() if remove == "the file from its parent" else remove_document(lab.ws, "book")
    assert set(lab.readings()) == {"r9"}
    assert kg_count(lab.ws, "Document") == (2 if remove == "the file from its parent" else 1)


# --- taking a whole document out ---

def test_removing_a_document_leaves_what_others_say(lab):
    lab.ingest(a=["The reading r1 is 410 N of S-1.", "The reading r2 is 1 N."])
    lab.ingest(b=["The reading r1 is 411 kN of S-1.", "The reading r3 is 2 N of S-3."])
    report = remove_document(lab.ws, "b")
    assert lab.readings() == {"r1": (410.0, "N"), "r2": (1.0, "N")} and lab.samples() == {"S-1"}
    assert _cites(lab) == {"r1": "a", "r2": "a"} and not lab.text("b") and report.removed_passages > 0
    assert {d["doc_id"] for d in kg_read(lab.ws, "Document", fields=["doc_id"])} == {"a"}
    assert {(r["type"], r["key"]) for r in report.removed} == {
        ("Reading", "r3"), ("Sample", "S-3"), ("OF_SAMPLE", "r3 -> S-3"), ("Document", "b")}
    assert not kg_count(lab.ws, "GivenRecord", where={"document_id": "b"})
    with pytest.raises(ValueError, match="no document 'b'"):
        remove_document(lab.ws, "b")
    lab.ingest(b=["The reading r3 is 2 N."])  # it can be ingested again
    assert "r3" in lab.readings()


def test_removing_a_document_takes_its_embedded_files(lab, tmp_path):
    from acumenwright.api import IngestSource, build_ingestion
    from tests.corpus._ooxml_fixtures import make_xlsx, packager
    from tests.ingestion.test_builder import _report_docx
    from tests.ingestion.test_reingest_live import _extract

    data = _report_docx(tmp_path, "one.docx", "The reading r1 is 410 N.")
    path = make_xlsx(tmp_path / "book.xlsx", [["Lab", "Note"], ["x", "y"]],
                     [(1, 1, "oleObject1.bin", packager("one.docx", data))])
    asyncio.run(build_ingestion(_extract, progress=lab.lines.append).aingest(
        lab.ws, [IngestSource(path=str(path), doc_id="book")], cache_dir=tmp_path / "cache"))
    assert kg_count(lab.ws, "Document") == 2 and set(lab.readings()) == {"r1"}
    remove_document(lab.ws, "book")
    assert [kg_count(lab.ws, name) for name in ("Document", "Reading", "Span", "GivenRecord")] == [0, 0, 0, 0]


def test_removing_a_document_from_before_the_lists_asks_what_ingestion_writes(lab):
    _before(lab, sheet=["The reading r1 is 410 N of S-1."])
    cited = kg_read(lab.ws, "Reading", fields=["span_id"])[0]["span_id"]
    kg_write(lab.ws, [KgNode("Remark", "remark_id", {"remark_id": "n1", "span_id": cited})])
    with pytest.raises(ValueError, match="Reading, Remark, Sample.*record_types"):
        remove_document(lab.ws, "sheet")
    assert set(lab.readings()) == {"r1"} and lab.text("sheet")  # nothing was touched
    report = remove_document(lab.ws, "sheet", record_types=["Reading", "Sample"])
    assert lab.readings() == {} and lab.samples() == set() and not lab.text("sheet")
    assert [(k["type"], k["key"]) for k in report.kept] == [("Remark", "n1")] and kg_count(lab.ws, "Remark") == 1


def test_a_removal_that_fails_says_so_and_can_be_run_again(lab, monkeypatch):
    lab.ingest(sheet=["The reading r1 is 410 N."])
    delete = type(lab.ws._store).kg_delete

    def failing(self, name, **selection):
        if name == "Span":
            raise RuntimeError("the store went away")
        return delete(self, name, **selection)

    monkeypatch.setattr(type(lab.ws._store), "kg_delete", failing)
    with pytest.raises(RuntimeError, match="the store went away"):
        remove_document(lab.ws, "sheet")
    monkeypatch.undo()
    remove_document(lab.ws, "sheet")
    assert [kg_count(lab.ws, name) for name in ("Document", "Reading", "Span", "GivenRecord")] == [0, 0, 0, 0]


# --- the ontology review queue ---

def _flag(lab, label, *documents, status="pending", quote=None):
    from acumenwright.api import TermFlag, flag_terms, set_flag_status
    from acumenwright.contracts.ontology_derivation import Evidence

    evidence = []
    for doc in documents:
        (span,) = [s for s in kg_read(lab.ws, "Span", where={"document_id": doc},
                                      fields=["span_id", "text", "parent_chunk_id"]) if (quote or label) in s["text"]]
        evidence.append(Evidence(unit_id="u", span_id=span["span_id"], chunk_id=span["parent_chunk_id"],
                                 quote=quote or label))
    (flag,) = asyncio.run(flag_terms(lab.ws, [TermFlag(kind="class", label=label, documents=list(documents),
                                                       evidence=evidence)]))
    if status != "pending":
        set_flag_status(lab.ws, flag.key, status)
    return flag.key


def test_the_review_queue_forgets_what_no_document_says(lab):
    tear, seam, moved = "A tear is noted here.", "A seam is noted here.", "A burst is noted here."
    lab.ingest(a=["The reading r1 is 410 N.", tear, seam, moved], b=["The reading r2 is 1 N.", seam])
    _flag(lab, "tear", "a")
    _flag(lab, "seam", "a", "b")
    _flag(lab, "burst", "a")
    decided = _flag(lab, "noted", "a", status="rejected", quote=tear)
    doc = lab.ingest(a=["The reading r1 is 410 N.", moved])["a"]
    flags = {f.label: f for f in term_flags(lab.ws)}
    assert set(flags) == {"seam", "burst"} and flags["seam"].documents == ["b"]
    assert [e.span_id.split(":")[0] for e in flags["seam"].evidence] == ["b"]
    (quote,) = flags["burst"].evidence  # its passage only moved, so the quote follows it
    assert kg_count(lab.ws, "Span", where={"span_id": quote.span_id, "parent_chunk_id": quote.chunk_id}) == 1
    assert [f.key for f in term_flags(lab.ws, status="rejected")] == [decided]
    assert [r["key"] for r in doc.removed if r["type"] == "OntologyFlag" and "properties" not in r] == ["concept:tear"]
    remove_document(lab.ws, "b")
    assert [f.label for f in term_flags(lab.ws)] == ["burst"]


def test_a_term_the_document_still_names_keeps_its_support(lab):
    lab.ingest(a=["The reading r1 is 410 N.", "A tear is noted here."])
    _flag(lab, "tear", "a")
    lab.ingest(a=["The reading r1 is 410 N.", "The tear was repaired."])
    (flag,) = term_flags(lab.ws)
    assert flag.documents == ["a"] and flag.evidence == []


def test_a_decision_made_during_the_clean_up_is_kept(lab, monkeypatch):
    from acumenwright.api import set_flag_status
    from acumenwright.ontology import flags as queue

    lab.ingest(a=["The reading r1 is 410 N.", "A tear is noted here."])
    key, settled = _flag(lab, "tear", "a"), queue._without_support

    def deciding(*args):
        out = settled(*args)
        if term_flags(lab.ws):
            set_flag_status(lab.ws, key, "accepted")
        return out

    monkeypatch.setattr(queue, "_without_support", deciding)
    lab.ingest(a=["The reading r1 is 410 N."])
    (flag,) = term_flags(lab.ws, status=None)
    assert flag.status == "accepted" and len(flag.evidence) == 1


def test_a_queue_that_cannot_be_updated_is_reported_and_done_the_next_time(lab, monkeypatch):
    from acumenwright.ontology import flags as queue

    lab.ingest(a=["The reading r1 is 410 N.", "A tear is noted here."])
    _flag(lab, "tear", "a")

    def failing(*_args):
        raise RuntimeError("the store went away")

    with monkeypatch.context() as broken:
        broken.setattr(queue, "_without_support", failing)
        with pytest.raises(RuntimeError, match="review queue.*the store went away"):
            remove_document(lab.ws, "a")
    assert lab.readings() == {} and len(term_flags(lab.ws)) == 1
    remove_document(lab.ws, "a")
    assert term_flags(lab.ws) == []


def test_an_entry_of_other_documents_is_left_alone(lab):
    from acumenwright.api import TermFlag, flag_terms
    from acumenwright.contracts.ontology_derivation import Evidence

    lab.ingest(a=["The reading r1 is 410 N."])
    twice = [Evidence(unit_id="u", quote="tear")] * 2
    asyncio.run(flag_terms(lab.ws, [TermFlag(kind="class", label="tear", documents=["elsewhere"], evidence=twice)]))
    before = term_flags(lab.ws)
    remove_document(lab.ws, "a")
    assert term_flags(lab.ws) == before
