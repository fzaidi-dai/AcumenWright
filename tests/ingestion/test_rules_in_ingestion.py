"""RC-2: ingestion checks a document's records against the pack's rules before it writes them, and says what broke."""

from __future__ import annotations

import asyncio

import pytest

from acumenwright.api import (
    EngineConfig,
    IngestionTuning,
    IngestSource,
    KgEdge,
    KgNode,
    StoreConfig,
    UnitExtraction,
    build_ingestion,
    kg_edges,
    kg_read,
    temporary_workspace,
)
from acumenwright.api.workspace import WorkspaceHandle

from tests.ingestion.test_builder import _FakeEmbedder, _FakeStore
from tests.ontology.test_rules import PREFIXES

class _Store(_FakeStore):
    """An empty graph: nothing is stored yet, so every read finds nothing."""

    def kg_read(self, node_type, **_kw):
        return []

    def kg_edges(self, from_type=None, **_kw):
        return []


PACK = PREFIXES + """
ex:ReadingNode a eng:KgVertexType ; eng:vertexName "Reading" ; eng:uniqueIndexOn "reading_id" ;
    eng:kgProperty "reading_id:STRING", "value:DOUBLE", "unit:STRING", "span_id:STRING", "confidence:STRING" .
ex:SampleNode a eng:KgVertexType ; eng:vertexName "Sample" ; eng:uniqueIndexOn "sample_id" ;
    eng:kgProperty "sample_id:STRING" .
ex:OfSample a eng:KgStructuralEdge ; eng:edgeName "OF_SAMPLE" .
"""
RULES = """
ex:ReadingRule a sh:NodeShape ; sh:targetClass ex:ReadingNode ;
    sh:property [ sh:path ex:value ; sh:minExclusive 0 ; sh:message "a reading is above zero" ] ,
                [ sh:path ex:unit ; sh:in ( "N" ) ; sh:severity sh:Warning ; sh:message "an unusual unit" ] ,
                [ sh:path ex:value ; sh:maxInclusive 900 ; sh:severity sh:Info ; sh:message "a high reading" ] .
"""
SHEET = "# Readings\n\n" + "\n\n".join(
    f"## Reading {name}\n\nThe reading {name} is {value} {unit}." for name, value, unit in
    (("good", 410, "N"), ("bad", -5, "N"), ("odd", 90, "lbf"), ("high", 950, "N")))


async def _extract(unit, *, source_doc_id):
    out = UnitExtraction()
    for line in unit.text.splitlines():
        if line.startswith("The reading "):
            _the, _reading, name, _is, value, unit_name = line.rstrip(".").split()
            out.nodes += [KgNode("Reading", "reading_id", {
                "reading_id": name, "value": float(value), "unit": unit_name, "span_id": unit.anchor.span_id,
                "confidence": "EXTRACTED"}), KgNode("Sample", "sample_id", {"sample_id": "S-1"})]
            out.edges.append(KgEdge("OF_SAMPLE", "Reading", "reading_id", name, "Sample", "sample_id", "S-1", {}))
    return out


def _pack(tmp_path, rules=RULES):
    path = tmp_path / "pack.ttl"
    path.write_text(PACK + rules)
    return str(path)


def _ingest(tmp_path, *, rules=RULES, store=None, extractor=_extract, saver=None, **kw):
    sheet = tmp_path / "readings.md"
    sheet.write_text(SHEET)
    config = EngineConfig(store=StoreConfig(host="x", port="0", user="u", password="p"), pack=_pack(tmp_path, rules))
    ws, lines = WorkspaceHandle(store or _Store(), config, "test"), []
    pipe = build_ingestion(extractor, embedder=_FakeEmbedder(), progress=lines.append, **kw)
    run = {"checkpointer": saver, "run_id": "r"} if saver else {}
    (doc,) = asyncio.run(pipe.aingest(ws, [str(sheet)], cache_dir=tmp_path / "cache", **run)).documents
    return doc, ws._store, lines


def _readings(store):
    return {n.props["reading_id"]: n.props["confidence"] for n in store.nodes if n.type == "Reading"}


def test_what_breaks_a_rule_is_left_out_marked_or_noted_and_the_report_says_so(tmp_path):
    doc, store, lines = _ingest(tmp_path)
    assert doc.dead_letter is None and doc.records == 7  # three readings, and the sample each unit names
    assert _readings(store) == {"good": "EXTRACTED", "odd": "AMBIGUOUS", "high": "EXTRACTED"}
    assert {e.from_key for e in store.edges} == {"good", "odd", "high"}
    assert {(b["severity"], b["key"], b["name"], b["value"]) for b in doc.rule_breaches} == {
        ("violation", "bad", "value", "-5.0"), ("warning", "odd", "unit", "lbf"), ("info", "high", "value", "950.0")}
    [warning] = [line for line in lines if "rules" in line]
    assert "readings_md" in warning and "1 violation, 1 warning, 1 info" in warning
    assert "Reading bad: a reading is above zero" in warning


def test_a_domain_writer_gets_the_checked_records_unit_by_unit(tmp_path):
    seen = []

    async def writer(source_doc_id, extractions):
        seen.extend([n.props["reading_id"] for n in e.nodes if n.type == "Reading"] for e in extractions)

    doc, _store, _lines = _ingest(tmp_path, writer=writer)
    names = [name for unit in seen for name in unit]
    assert names == ["good", "odd", "high"] and len(seen) == doc.units  # the refused record's unit is there, emptier


def test_records_of_different_units_are_checked_together(tmp_path):
    """The rule needs a link that another unit gives."""
    async def split(unit, *, source_doc_id):
        out = await _extract(unit, source_doc_id=source_doc_id)
        if "reading good" in unit.text:
            out.edges = []
        elif "reading odd" in unit.text:
            out.edges.append(KgEdge("OF_SAMPLE", "Reading", "reading_id", "good", "Sample", "sample_id", "S-1", {}))
        return out

    rule = """ex:R a sh:NodeShape ; sh:targetClass ex:ReadingNode ;
        sh:property [ sh:path ex:OF_SAMPLE ; sh:minCount 1 ] ."""
    doc, store, _lines = _ingest(tmp_path, rules=rule, extractor=split)
    assert doc.rule_breaches == [] and "good" in _readings(store)


def test_a_pack_without_rules_changes_nothing_and_says_nothing(tmp_path):
    doc, store, lines = _ingest(tmp_path, rules="")
    assert set(_readings(store)) == {"good", "bad", "odd", "high"} and doc.rule_breaches == []
    assert not [line for line in lines if "rules" in line]


def test_a_rule_that_cannot_work_stops_the_run_before_any_document(tmp_path):
    calls = []

    async def extractor(unit, *, source_doc_id):
        calls.append(unit)
        return UnitExtraction()

    with pytest.raises(ValueError, match="'valeu'"):
        _ingest(tmp_path, rules=RULES.replace("ex:value ; sh:minExclusive", "ex:valeu ; sh:minExclusive"),
                extractor=extractor)
    assert not calls


def test_a_document_whose_write_fails_still_reports_what_broke(tmp_path):
    class _Down(_Store):
        def kg_write(self, nodes, edges=(), *, ensure_edges=False):
            if any(n.type == "Reading" for n in nodes):
                raise RuntimeError("the database is down")

    doc, _store, _lines = _ingest(tmp_path, store=_Down())
    assert "database is down" in doc.dead_letter and len(doc.rule_breaches) == 3


def test_a_last_check_that_fails_is_reported_and_loses_nothing_already_written(tmp_path):
    class _DownLater(_Store):
        def kg_read(self, node_type, **_kw):
            if self.nodes and node_type != "GivenRecord":  # the document's records are written; only the last check is left
                raise RuntimeError("the database is down")
            return []

    doc, store, _lines = _ingest(tmp_path, store=_DownLater())
    assert "database is down" in doc.dead_letter and doc.records == 7 and len(_readings(store)) == 3
    assert len(doc.rule_breaches) == 3


def test_the_report_survives_a_strict_checkpointer(tmp_path):
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

    saver = InMemorySaver(serde=JsonPlusSerializer(allowed_msgpack_modules=None))
    doc, _store, _lines = _ingest(tmp_path, saver=saver)
    assert len(doc.rule_breaches) == 3


def test_a_property_the_pack_does_not_list_is_reported_and_still_written(tmp_path):
    async def misspells(unit, *, source_doc_id):
        out = await _extract(unit, source_doc_id=source_doc_id)
        for n in out.nodes:
            if n.type == "Reading":
                n.props["valeu"] = n.props.pop("value")
        return out

    doc, store, lines = _ingest(tmp_path, rules="", extractor=misspells)
    assert doc.undeclared_properties == {"Reading": ["valeu"]} and len(_readings(store)) == 4
    assert [line for line in lines if "Reading was given properties the pack does not list: valeu" in line]


@pytest.mark.store
@pytest.mark.parse
@pytest.mark.embed
def test_a_live_ingest_leaves_out_what_breaks_a_rule(tmp_path):
    sheet = tmp_path / "readings.md"
    sheet.write_text(SHEET)
    config = EngineConfig(store=StoreConfig.from_env(), pack=_pack(tmp_path))
    with temporary_workspace(config, prefix="rc2") as ws:
        report = asyncio.run(build_ingestion(_extract).aingest(ws, [str(sheet)], cache_dir=tmp_path / "cache"))
        (doc,) = report.documents
        readings = kg_read(ws, "Reading", fields=["reading_id", "confidence"])
        links = kg_edges(ws, edge_type="OF_SAMPLE", select={"reading": "outV().reading_id"})
    print(readings, doc.rule_breaches)
    assert doc.dead_letter is None
    assert {r["reading_id"]: r["confidence"] for r in readings} == {
        "good": "EXTRACTED", "odd": "AMBIGUOUS", "high": "EXTRACTED"}
    assert sorted(e["reading"] for e in links) == ["good", "high", "odd"]
    assert {(b["severity"], b["key"]) for b in doc.rule_breaches} == {
        ("violation", "bad"), ("warning", "odd"), ("info", "high")}


@pytest.mark.store
@pytest.mark.parse
@pytest.mark.embed
def test_a_live_reingest_removes_the_refused_older_copy_of_its_own_document_only(tmp_path):
    def sources(**readings):
        out = []
        for doc_id, lines in readings.items():
            path = tmp_path / f"{doc_id}.md"
            path.write_text("# Readings\n\n" + "\n\n".join(f"The reading {line}." for line in lines))
            out.append(IngestSource(path=str(path), doc_id=doc_id))
        return out

    config = EngineConfig(store=StoreConfig.from_env(), pack=_pack(tmp_path))
    with temporary_workspace(config, prefix="rc2re") as ws:
        def ingest(**readings):
            report = asyncio.run(build_ingestion(_extract).aingest(ws, sources(**readings), cache_dir=tmp_path / "c"))
            assert report.failed == 0, report
            return report.documents[0]

        def stored():
            return {r["reading_id"]: (r["value"], r["span_id"].split(":")[0])
                    for r in kg_read(ws, "Reading", fields=["reading_id", "value", "span_id"])}

        ingest(sheet=["r1 is 410 N", "r2 is 300 N"])
        ingest(other=["r3 is 200 N"])
        assert stored() == {"r1": (410.0, "sheet"), "r2": (300.0, "sheet"), "r3": (200.0, "other")}
        doc = ingest(sheet=["r1 is -5 N", "r2 is 300 N", "r3 is -7 N"])  # r3 is the other document's record
        print(stored(), doc.removed, doc.rule_breaches)
        assert stored() == {"r2": (300.0, "sheet"), "r3": (200.0, "other")}
        assert doc.removed == [{"type": "OF_SAMPLE", "key": "r1 -> S-1"}, {"type": "Reading", "key": "r1"}]
        assert doc.kept == []  # this version gave r3 only as a refused record, so it is not this document's to keep
        links = kg_edges(ws, edge_type="OF_SAMPLE", select={"reading": "outV().reading_id"})
        assert sorted(e["reading"] for e in links) == ["r2", "r3"]


@pytest.mark.store
@pytest.mark.parse
@pytest.mark.embed
def test_a_live_run_does_not_depend_on_the_order_of_its_documents(tmp_path):
    """A reading needs its sample's country, which another document of the same run gives."""
    pack = tmp_path / "pack.ttl"
    pack.write_text(PACK.replace('"sample_id:STRING"', '"sample_id:STRING", "country:STRING", "span_id:STRING"') + """
        ex:C a sh:NodeShape ; sh:targetClass ex:ReadingNode ; sh:property
            [ sh:path ( ex:OF_SAMPLE ex:country ) ; sh:minCount 1 ; sh:message "the country is known" ] ,
            [ sh:path ex:value ; sh:minExclusive 0 ; sh:message "a reading is above zero" ] .""")

    async def extract(unit, *, source_doc_id):
        if source_doc_id == "samples":
            return UnitExtraction(nodes=[KgNode("Sample", "sample_id", {
                "sample_id": "S-1", "country": "PK", "span_id": unit.anchor.span_id})])
        return await _extract(unit, source_doc_id=source_doc_id)

    def source(doc_id, text):
        (tmp_path / f"{doc_id}.md").write_text(text)
        return IngestSource(path=str(tmp_path / f"{doc_id}.md"), doc_id=doc_id)

    readings = source("readings", "The reading r1 is 410 N.\n\nThe reading r2 is -5 N.")
    samples = source("samples", "Sample S-1 comes from Pakistan.")
    tuning = IngestionTuning(document_concurrency=1)
    results = []
    for number, order in enumerate(([readings, samples], [samples, readings])):
        config = EngineConfig(store=StoreConfig.from_env(), pack=str(pack))
        with temporary_workspace(config, prefix=f"rc2o{number}") as ws:
            report = asyncio.run(build_ingestion(extract, tuning=tuning).aingest(ws, order, cache_dir=tmp_path / "c"))
            doc = next(d for d in report.documents if d.doc_id == "readings")
            results.append(({r["reading_id"] for r in kg_read(ws, "Reading", fields=["reading_id"])},
                            {e["r"] for e in kg_edges(ws, edge_type="OF_SAMPLE", select={"r": "outV().reading_id"})},
                            {(b["key"], b["message"]) for b in doc.rule_breaches}, report.failed))
    print(results)
    assert results[0] == results[1] == ({"r1"}, {"r1"}, {("r2", "a reading is above zero")}, 0)
