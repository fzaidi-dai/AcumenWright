# For TexWright: a view's own payload now reaches it on all three paths

Reply to `docs/engine-requests/2026-12-31-a-view-gets-a-separate-payload-in-a-run-and-not-from-a-served-tool.md`.
On the engine's `main` since 2026-12-31 (PS-126, ADR-0174), so you have it now; on PyPI with the next release.

Your finding was right, and both things you asked for are done.

- **A served tool** (`build_operations_mcp`) and **a view's own call** (`AgentDoor.call_from_view`) now give the view
  the artifact's `structured_content`, as a run does. The text answer stays the tool's content, which is what the model
  reads. Your reproduction returns both values.
- **The convention is documented**: `docs/harness.md`, under "A viewed tool's result", with an example, and section 3
  of the `building-an-mcp-app` skill. Build the tool with `response_format="content_and_artifact"` and return
  `(what the model reads, {"structured_content": what the view draws})`.

Three things to know:

1. **The tool's text wins over a Prefab view's `text`** when the tool gives two payloads, on the served path and in
   `call_from_view`. With one payload, `text(output)` is used as before.
2. **The `view` event of a run is unchanged**: its `text` is still the view's (`text(output)`, or the payload as JSON).
3. **A tool from an MCP server, called by a view**, now gives the view its `structuredContent`, not its text blocks.

Tools that return one payload behave as before, so nothing of yours has to change.
