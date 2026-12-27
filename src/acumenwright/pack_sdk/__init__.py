"""The pack SDK: the stable building blocks a DOMAIN PACK's code builds on (PS-8b, G21).

Two declared tiers, both with the same compatibility promise (a breaking change only in a breaking release, with a
migration note):

- `acumenwright.api` -- what a PRODUCT's seam uses: config, workspaces, invokers, KG reads/writes, document parsing,
  ingestion and its hook contracts, usage/trace correlation, answer generation, pack loading.
- `acumenwright.pack_sdk` (this module) -- what a PACK's own code additionally needs to implement capabilities: the
  identifiers and provenance types, the model seam (model resolution, structured output, streaming), the LangGraph
  scaffold, the store protocol, the generic capabilities a pack composes (explicit-model generation and judging,
  entity resolution, reranking, embedding, parsing, chunking, the default segmenter, the ingestion stages), and
  capability plumbing.

A pack imports from `acumenwright.api` and `acumenwright.pack_sdk` (and its own modules) only; anything else in the
engine is internal and may change. Everything here is a re-export of the engine's own object (no copies). Where a
name would clash with `acumenwright.api` (which takes a workspace), the explicit form is renamed here:
`agenerate_answer_with_model`, `ajudge_spans_with_judge`, `GraphExtractor`, `parse_docling_bytes` /
`aparse_docling_bytes`.
"""
from __future__ import annotations

from acumenwright.capabilities.answer_generator import agenerate_answer as agenerate_answer_with_model
from acumenwright.capabilities.answer_generator import answer_model_for
from acumenwright.api.workspace import workspace_embedder
from acumenwright.capabilities.ard import AgentBoundary, CapabilityInterface, Pricing, ResponseBounds, SkillRuntime
from acumenwright.capabilities.disambiguation import disambiguate
from acumenwright.capabilities.document_parse import (
    INGEST_PARSE_DEADLINE_S,
    SourceDocument,
    aparsed_source_document,
    parsed_source_document,
    parsed_text_document,
)
from acumenwright.capabilities.document_scope import UnknownDocumentError, validate_documents
from acumenwright.capabilities.embedding_profiles import build_ingest_embedder
from acumenwright.capabilities.entity_resolution import ResolutionResult, resolve_entities
from acumenwright.capabilities.graph_query import GraphAnswer, graph_query
from acumenwright.capabilities.graph_storage import GraphWriter, to_graph
from acumenwright.capabilities.invoke import capability_impl
from acumenwright.capabilities.manifests import RLM_GRANTED_SUBAGENTS
from acumenwright.capabilities.parsing import TieredOCRParser
from acumenwright.capabilities.registry import CapabilityRegistry
from acumenwright.capabilities.remote_encoders import post_json, stack_url
# PS-39: `query_embedder` is public on `acumenwright.api` (a product seam may not import this tier); it stays importable
# here, outside `__all__`, so packs written against 0.7 to 0.9 keep working.
from acumenwright.capabilities.remote_encoders import query_embedder  # noqa: F401
from acumenwright.capabilities.reranking import BGEReranker
from acumenwright.capabilities.retrieval_core import cosine, typed_constraint_match_rank
from acumenwright.capabilities.rlm_chunking import StructuralModelFallbackDiscoverer, achunk_texts
from acumenwright.capabilities.span_relevance_judgment import ajudge_spans as ajudge_spans_with_judge
from acumenwright.capabilities.span_relevance_judgment import build_arelevance_judge_fn, finalize_verdict
from acumenwright.contracts.extraction import EntityMention, ExtractionResult, run_extractors
from acumenwright.contracts.extraction import Extractor as GraphExtractor
from acumenwright.contracts.graph import EntityNode, RelationshipFact
from acumenwright.contracts.identifiers import ChunkId, EntityId, canonical_source_doc_id
from acumenwright.contracts.provenance import ConfidenceTag, GraphFact, Provenance
from acumenwright.contracts.span import to_span_record
from acumenwright.corpus.canonicalize import EntityRules
from acumenwright.corpus.document_parser import (
    LEADING_ENUM,
    document_to_sections,
    is_bare_heading,
    section_number,
)
from acumenwright.corpus.document_parser import aparse_document_bytes as aparse_docling_bytes
from acumenwright.corpus.document_parser import parse_document_bytes as parse_docling_bytes
from acumenwright.ingestion.builder import IngestionStages
from acumenwright.ingestion.segment import segment_layout
from acumenwright.models.profiles import decision_profile, model_for
from acumenwright.models.seam import (
    ModelCallTimeout,
    astream_text,
    build_model,
    build_structured,
    call_description,
    model_deadline_s,
    resolve_connection,
)
from acumenwright.models.tag_structured import build_tag_structured, field_kind
# PS-32: `start_generation` / `finish_generation` / `tracing_on` are public on `acumenwright.api` (the agent harness may
# import only `api`); they stay importable here, outside `__all__`, so packs written against 0.7 to 0.9 keep working.
from acumenwright.models.tracing import finish_generation, start_generation, tracing_on  # noqa: F401
from acumenwright.models.usage import usage_capturing
from acumenwright.models.weights import models_dir
from acumenwright.util.devices import torch_device
from acumenwright.ontology.pack_schema import KgVertexType, load_kg_schema
from acumenwright.ontology.rules import PackRules, load_pack_rules
from acumenwright.ontology.registry import EntityRegistry, RegistryRecord
from acumenwright.store.arcadedb import SPAN_TYPE
from acumenwright.store.seam import Store
from acumenwright.subgraphs.graph_extraction import build_graph_extraction
from acumenwright.subgraphs.scaffold import DEFAULT_RETRY, TransientExtraction, business_span, dead_letter, raw_llm_span
from acumenwright.util.concurrent import map_concurrent

__all__ = [
    # identifiers, provenance, graph + extraction contracts
    "ChunkId", "EntityId", "canonical_source_doc_id", "ConfidenceTag", "GraphFact", "Provenance",
    "EntityMention", "ExtractionResult", "GraphExtractor", "run_extractors", "EntityNode", "RelationshipFact",
    "to_span_record",
    # the store protocol
    "Store", "SPAN_TYPE",
    # the model seam + its observability
    "model_for", "decision_profile", "build_model", "build_structured",
    "build_tag_structured", "field_kind", "astream_text", "resolve_connection", "ModelCallTimeout",
    "model_deadline_s", "call_description", "usage_capturing",
    "models_dir",
    "torch_device",  # PS-55: a pack's own torch model never lands on Metal unless asked
    # the LangGraph scaffold
    "DEFAULT_RETRY", "TransientExtraction", "business_span", "dead_letter", "raw_llm_span",
    # generic capabilities a pack composes
    "agenerate_answer_with_model", "answer_model_for", "ajudge_spans_with_judge", "build_arelevance_judge_fn",
    "finalize_verdict", "disambiguate", "resolve_entities", "ResolutionResult", "EntityRules", "EntityRegistry",
    "RegistryRecord", "to_graph", "GraphWriter", "build_graph_extraction", "graph_query", "GraphAnswer", "BGEReranker",
    "build_ingest_embedder", "typed_constraint_match_rank", "cosine", "post_json", "stack_url",
    # documents, parsing and chunking
    "SourceDocument", "parsed_source_document", "aparsed_source_document", "parsed_text_document",
    "INGEST_PARSE_DEADLINE_S", "TieredOCRParser", "parse_docling_bytes", "aparse_docling_bytes",
    "document_to_sections", "LEADING_ENUM", "is_bare_heading", "section_number", "StructuralModelFallbackDiscoverer",
    "achunk_texts", "IngestionStages", "UnknownDocumentError", "validate_documents",
    "segment_layout",  # PS-61: the default `Segmenter`, so a pack's segmenter can delegate to it and adjust its spans
    # capability plumbing
    "capability_impl", "CapabilityRegistry", "ResponseBounds", "RLM_GRANTED_SUBAGENTS",
    "AgentBoundary",  # AG-1 (ADR-0161): an agent capability's boundary
    "Pricing",  # CR-3 (ADR-0162): what a call costs in credits; optional
    "CapabilityInterface", "SkillRuntime",  # PS-38 (G23): the manifest's typed-interface and skill-runtime fields
    "workspace_embedder",  # PS-38 (G22): the workspace's query embedder, from its embedding profile
    # pack schema + concurrency
    "KgVertexType", "load_kg_schema", "PackRules", "load_pack_rules", "map_concurrent",
]
