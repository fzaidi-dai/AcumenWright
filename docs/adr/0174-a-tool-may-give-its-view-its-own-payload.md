# ADR-0174: A tool may give its view a payload apart from what the model reads

**Status:** accepted · **Date:** 2026-12-31 · **Builds on:** ADR-0164, ADR-0166

## Context

A result a person scans, such as a table, is often too large for a model to read whole, so a tool gives the model a
summary or a part. A view then has to draw the full result, not the model's copy. In a run this already worked:
`ShowTheViews` gives the view the `structured_content` of the tool message's artifact when there is one. A tool served
over MCP (`build_operations_mcp`) and a view's own call (`AgentDoor.call_from_view`) called the tool plainly, which
returns the content alone, so one page was given two shapes for one tool. The convention was not documented. Reported
by TexWright on 0.28.0.

## Decision

1. **The convention.** A LangChain tool built with `response_format="content_and_artifact"` returns
   `(what the model reads, {"structured_content": what the view draws})`. It is the shape an MCP tool's result already
   has in `langchain-mcp-adapters`, so a product's own tool and a tool from an MCP server are read the same way.
2. **All three paths give the view the artifact's payload and keep the content as the text.** The served tool and the
   view's own call go through one function, `acalled_for_a_view`, which calls such a tool with a tool call, as a run
   does. A tool with any other response format is called as before.
3. **The tool's text wins over a Prefab view's `text`** when the tool gave two payloads, because over MCP that text is
   what the model reads. With one payload a Prefab view's `text(output)` is used, as before.

## Consequences

- A view-only payload is not held by `PassByReference` and is not counted against the model's context.
- A tool from an MCP server, called by a view, now gives the view its `structuredContent` instead of its text blocks.
- The view event of a run still carries the view's own text (`text(output)` or the payload as JSON), for the client.
