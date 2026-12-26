"""Your ontology's rules, enforced: a record that breaks one stays out of the graph, and the report says why.

The pack (`ontology_rules_data/pack.ttl`) declares tensile tests and batches, and five rules about them in SHACL, the
standard language for such rules. The lab sheet has a reading of zero, a slipped decimal point, a test with no batch, one
with no operator and one in the wrong unit. The extractor copies the sheet as it is; it knows none of the rules.

No model is called. Prerequisite (docs/installation.md): ArcadeDB running, with ARCADEDB_* in a .env at the repo root.

Run from the repo root:
    uv run python examples/ontology_rules.py
"""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from dotenv import load_dotenv

from rag_wright.api import (
    EngineConfig,
    IngestSource,
    KgEdge,
    KgNode,
    StoreConfig,
    UnitExtraction,
    build_ingestion,
    kg_read,
    open_workspace,
)

DATA = Path(__file__).resolve().parent / "ontology_rules_data"
PACK_TTL = DATA / "pack.ttl"
SHEET = DATA / "autumn_lab_sheet.md"


async def extract(unit, *, source_doc_id):
    """One row of the sheet -> a test, its batch and the link between them, each as the sheet has it."""
    out, row = UnitExtraction(), unit.table_row
    if row is None:
        return out
    cite = {"span_id": unit.anchor.span_id, "confidence": "EXTRACTED"}
    test, batch = row.cell("Test"), row.cell("Batch")
    values = {name.lower(): row.cell(name) for name in ("Strength", "Unit", "Operator") if row.cell(name)}
    if "strength" in values:
        values["strength"] = float(values["strength"])
    out.nodes.append(KgNode("TensileTest", "test_id", {"test_id": test, **values, **cite}))
    if batch:
        out.nodes.append(KgNode("ProductionBatch", "batch_id", {"batch_id": batch, **cite}))
        out.edges.append(KgEdge("OF_BATCH", "TensileTest", "test_id", test, "ProductionBatch", "batch_id", batch, {}))
    return out


async def main(corpus: str = "ontology_rules_demo"):
    load_dotenv()
    ws = open_workspace(EngineConfig(store=StoreConfig.from_env(), pack=str(PACK_TTL)), corpus=corpus, reset=True)
    pipeline, sheet = build_ingestion(extract), SHEET.read_text(encoding="utf-8")

    async def ingest(text: str, cache: str):
        source = IngestSource(data=text.encode(), name=SHEET.name, table_mode="record")
        [document] = (await pipeline.aingest(ws, [source], cache_dir=cache)).documents
        tests = {t["test_id"]: t for t in kg_read(ws, "TensileTest", fields=["test_id", "strength", "confidence"])}
        print("\nwhat broke a rule:")
        for b in document.rule_breaches:
            print(f"  {b['severity']:9} {b['key']}: {b['message']}")
        print("in the graph:", ", ".join(f"{name} {t['strength']:g} {t['confidence']}" for name, t in sorted(tests.items())))
        return document, tests

    with tempfile.TemporaryDirectory() as cache:
        first = await ingest(sheet, cache)
        # The lab tests B-3002 again and corrects its sheet. The same document, ingested again, now gives a good record.
        second = await ingest(sheet.replace("| B-3002 | 0 |", "| B-3002 | 398 |"), cache)
    return first, second, ws


if __name__ == "__main__":
    asyncio.run(main())
