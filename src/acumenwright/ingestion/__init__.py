"""The engine's generic ingestion mechanism (ADR-0124): domain-neutral default hooks, and (ING-4) the builder."""
from __future__ import annotations

from acumenwright.ingestion.builder import DocumentReport, IngestionPipeline, IngestionReport, build_ingestion
from acumenwright.ingestion.evaluate import DocumentEvaluation, IngestionEvaluation, aevaluate_ingestion, evaluate_ingestion
from acumenwright.ingestion.group import DEFAULT_MAX_UNIT_CHARS, group_units
from acumenwright.ingestion.layout import chunk_layouts, layout_kind, text_layout
from acumenwright.ingestion.segment import segment_layout
from acumenwright.ingestion.tables import table_rows

__all__ = ["DocumentEvaluation", "IngestionEvaluation", "aevaluate_ingestion", "evaluate_ingestion", "DocumentReport", "IngestionPipeline", "IngestionReport", "build_ingestion", "DEFAULT_MAX_UNIT_CHARS", "chunk_layouts", "group_units", "layout_kind", "segment_layout", "table_rows", "text_layout"]
