# Authoring capabilities

A capability is a named, discoverable unit of work, registered in the runtime catalog and publishable as an ARD
(Agentic Resource Discovery, `urn:air`) entry. Your domain registers its own; the engine invokes them by name with no
engine edit. The full workflow and definition of done is the `authoring-a-capability` skill; this page orients.

Capability code imports only `acumenwright.api` and `acumenwright.pack_sdk` ([the API reference](../api/README.md));
the rest of the engine is internal.

## The manifest and the kinds

A frozen `CapabilityManifest` (`acumenwright.api`) has `slug`, `kind`, `display_name`, `description`,
`representative_queries` (2 to 5 task-like examples; discovery ranks on them), `impl_ref` (`"module:attr"`, the
factory `(resources, inputs) -> result`), `golden_eval_ref` (its eval), `tags`, `response_bounds`,
`capability_interface`, for agent skills `requires` and `skill_runtime`, and for an agent its boundary, `agent`.

| kind | what it is | how it runs |
|---|---|---|
| `subgraph` | a composite pipeline | `ainvoke_subgraph(slug, inputs, resources=ws)` |
| `model` | a model-backed decision (classifier, decision model, LLM step) | `invoke_model` / `ainvoke_model(slug, inputs, resources=ws)` |
| `function` | a deterministic function | imported by the code that composes it, or `ainvoke_function(slug, inputs, resources=ws)` when it declares an `impl_ref` |
| `agent` | a whole agent, where the model itself decides the next step | `ainvoke_agent(slug, inputs, resources=ws)` |
| `agent_skill` | authored `SKILL.md` knowledge | loaded into an agent |
| `mcp_tool` | a tool on a deployed MCP server | served by that server |

`subgraph`, `model` and `agent` capabilities are invoked by name, and so is a `function` that declares an `impl_ref`
(ADR-0156, ADR-0161, ADR-0166). The invoker imports the `impl_ref` lazily, binds the workspace's models and opens a
trace span; there is no engine-owned table to edit. A `model` factory may be sync (run off the event loop) or async.
Cost is collected by the caller's `measure_usage()`.

## An agent, called by name

An `agent` is a product's agent registered like any other capability, so other code, another agent or an MCP client
calls it without knowing how it is built. It is built on the harness tier (`acumenwright.harness`, the
`building-an-agent-harness` skill).

- **Its manifest declares its boundary**: `agent=AgentBoundary(...)` from `acumenwright.pack_sdk`, with
  `inputContract` and `outputContract` (`"module:attr"` pointers to Pydantic models), `mayPause` (it may stop to ask
  a person), `degrade` (the output it returns when it produces none), `entry`, `codeMode` and `sandboxProfile`. The
  `impl_ref` points to a factory `(resources) -> AgentCapability`.
- **Calling it**: `await ainvoke_agent(slug, inputs, resources=ws)` returns an `AgentResult` that is done, suspended
  or degraded. A suspended run is resumed with `run_id=` and `answer=`. An output that is missing or does not fit its
  contract comes back degraded, with the manifest's degrade value, never as an exception.
- **Agents inside agents**: a caller passes `limits=` down, so the inner agent spends from the outer run's budget,
  and its questions pass up to the person.
- **Published and served**: `publish(slug)` writes its ARD card with both contracts as JSON Schema, and
  `build_capability_mcp(slug, resources=ws)` serves it over MCP.

`agent_contracts(slug)` resolves the two contracts. The full description is in the `authoring-a-capability` skill and
[the agent harness](../harness.md).

## Registering, as a pack

```python
# my_product/caps/pack.py
from acumenwright.api import engine_capabilities, register_canonical_slugs, register_capability

MY_SPECS = ()                      # your CapabilityManifest objects
USED = {"jev_decision"}            # the engine capabilities you call

def register() -> None:
    register_canonical_slugs({m.slug for m in MY_SPECS})
    engine = {m.slug: m for m in engine_capabilities()}
    missing = USED - engine.keys()
    if missing:
        raise RuntimeError(f"engine no longer offers {missing}")
    for m in (*(engine[s] for s in USED), *MY_SPECS):
        register_capability(m)
```

Load it with `load_pack("my_product.caps.pack")`. A pack that builds on another registers that one first.

- **The catalog starts empty.** The engine's own capabilities (`generation`, `vision_to_text`,
  `span_relevance_judgment`, `jev_decision`, the RLM skills) are registered only if you do; an unregistered slug
  raises `KeyError` at invoke time. Register only what you call, since every registered capability enters
  `discover()`'s pool.
- **Any slug registers and invokes.** Publishing the ARD manifest with `publish(slug, root=...)` or
  `publish_all(root=...)` (root defaults to `ARD_REGISTRY_ROOT`, else `~/.air/registry`) requires the slug in
  `canonical_capability_slugs()`, which is why `register()` adds yours first.
- **One catalog per process.** Registering a slug replaces it for every workspace, mid-run included; register once
  at startup. For per-tenant implementations, use separate processes or one slug per implementation.
- **Discovery**: `capability_index()` lists what exists; `discover(task, resources=ws)` ranks the catalog by
  embedding similarity to a task.

## Compose the engine's primitives

Build on the public primitives rather than re-registering them: `kg_read`, `kg_edges`, `kg_write`, `span_search` /
`aspan_search` (hybrid dense and sparse span search with a dense floor, returning cited spans), `ws.embedder`,
`agenerate_answer`, `ajudge_spans`, `parse_document`, and on the pack tier `cosine`,
`typed_constraint_match_rank` and `BGEReranker`.

## Definition of done

An `impl_ref` for an invokable kind, an eval written first (`golden_eval_ref`, the `creating-evals` skill), a
canonical slug so the ARD manifest publishes, and your own copy of the checks in
`tests/capabilities/test_authoring_contract.py` (a canonical slug, a real kind, the invoker's kind matching the
manifest) run over your pack. Next: [Classification and decision models](classification-and-decision-models.md).
