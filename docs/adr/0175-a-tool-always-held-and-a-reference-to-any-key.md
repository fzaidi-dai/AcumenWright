# ADR-0175: A product names the tools whose results are always held, and a reference names any key

**Status:** accepted · **Date:** 2026-12-31 · **Builds on:** ADR-0148

## Context

Large results are passed by reference (ADR-0148): a product tool's result over `AgentDefinition.hold_over` is held, and
the model is shown a reference. Two limits were reported by TexWright on 0.28.0.

1. **One threshold decided two different things.** `hold_over` is both the size over which a tool's result is held and
   the size over which a worker report's field is held. A product could exempt a tool (`shown_in_full`) but could not
   say the opposite. A listing under the threshold reached the model whole, rows and all; lowering the threshold to
   catch it also held report fields such as a long finding, which the orchestrator needs to read.
2. **A reference could name only keys that are plain words.** A step was `.name`, with `name` an identifier. A column
   named `Parent.number`, or a result keyed by a record's number, could not be named, and a held list could not be
   indexed at all.

## Decision

1. **`AgentDefinition.always_held: frozenset[str]`**, beside `shown_in_full`. A tool named there has its result held
   whatever its size. What is never held stays never held: a failure, a repeat served from the record, content that is
   not text. `hold_over` still decides every other tool's result and every report field.
2. **Two contradictions are refused when the definition is made:** a tool in both `always_held` and `shown_in_full`,
   and `always_held` with `hold_over=None`, which would hold nothing without saying so.
3. **A reference is an id followed by steps, each on its own:** `.field`, `["any key"]` (either quote, a backslash
   before a quote inside it), `[n]` one item, `[]` every item. The forms written before mean what they meant.

## Consequences

- A product decides holding by what a tool is for, not only by how long its result happens to be.
- A held list is addressable: `@h3f9a2c41d0[2]`, `@h3f9a2c41d0[].lot_id`.
- Text such as `@h3f9a2c41d0[2]` in a model's answer is now read as a reference to an item, where before the `[2]` was
  left as text after the whole result.
- The words every model is shown about references (`EXPLAINED`, `read_result`, the signpost) name the quoted form.
- A per-tool threshold was considered and not built: no case needs a size between "always" and the product's one.
