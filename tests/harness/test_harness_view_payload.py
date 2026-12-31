"""A tool may give its view a payload apart from what the model reads (ADR-0174): a LangChain tool with
`response_format="content_and_artifact"` returns `(what the model reads, {"structured_content": what the view draws})`.
The view is given the second on every path that draws it: in a run (`ShowTheViews`, tested with the view event), from
a tool served over MCP, and from a view's own call. The text answer stays what the model reads."""
import dataclasses
import json

from langchain_core.tools import StructuredTool

from acumenwright.api import HtmlView, PrefabView
from acumenwright.harness import AgentDoor
from acumenwright.harness.shown import acalled_for_a_view
from tests.harness.fabric import _a_context, _fabric, _resources, _settings

FOR_THE_MODEL = {"result": "2 rows", "rows": [1]}
FOR_THE_VIEW = {"result": "2 rows", "rows": [1, 2]}
PAGE = HtmlView(html="<!doctype html><title>rows</title>")


async def _big_table(n: int = 1):
    """A table too large for the model to read whole."""
    return FOR_THE_MODEL, {"structured_content": FOR_THE_VIEW}


async def _small_table(n: int = 1) -> dict:
    """A table the model reads whole."""
    return FOR_THE_MODEL


BIG = StructuredTool.from_function(coroutine=_big_table, name="big_table", response_format="content_and_artifact")
SMALL = StructuredTool.from_function(coroutine=_small_table, name="small_table")


class _Surface:
    exposed_names = ("big_table", "small_table")

    def build(self, context, resources, only=None):
        return [tool for tool in (BIG, SMALL) if only is None or tool.name in only]


def _rows(output: dict):
    from prefab_ui.components import Text

    return Text(content=f"rows {output['rows']}")


def _door(views: dict) -> AgentDoor:
    return AgentDoor(definition=dataclasses.replace(_fabric(), surface=_Surface(), views=views), settings=_settings(),
                     resources_for=lambda context: _resources())


def _server(views: dict):
    from acumenwright.harness.mcp import build_operations_mcp

    return build_operations_mcp(_Surface(), only={"big_table", "small_table"}, scope_for=lambda token: None,
                                resources_for=lambda scope: None, name="rows", views=views)


async def test_a_tool_with_a_payload_for_its_view_gives_both():
    assert await acalled_for_a_view(BIG, {"n": 1}) == (FOR_THE_VIEW, json.dumps(FOR_THE_MODEL))


async def test_a_tool_with_one_payload_gives_it_and_no_text_of_its_own():
    assert await acalled_for_a_view(SMALL, {"n": 1}) == (FOR_THE_MODEL, None)


async def test_a_views_own_call_is_given_the_views_payload_and_the_models_text():
    result = await _door({"big_table": PAGE}).call_from_view(_a_context(), "big_table", {"n": 1})

    assert result == {"content": [{"type": "text", "text": json.dumps(FOR_THE_MODEL)}],
                      "structuredContent": FOR_THE_VIEW, "isError": False}


async def test_a_views_own_call_draws_a_prefab_view_from_the_views_payload():
    view = PrefabView(render=_rows, text=lambda output: f"{len(output['rows'])} rows drawn")
    result = await _door({"big_table": view}).call_from_view(_a_context(), "big_table", {"n": 1})

    assert "rows [1, 2]" in str(result["structuredContent"])
    assert result["content"][0]["text"] == json.dumps(FOR_THE_MODEL)  # the tool's own text, not the view's


async def test_a_views_own_call_of_a_tool_with_no_view_is_given_the_payload_too():
    result = await _door({}).call_from_view(_a_context(), "big_table", {"n": 1})

    assert result["structuredContent"] == FOR_THE_VIEW and result["content"][0]["text"] == json.dumps(FOR_THE_MODEL)


async def test_a_served_tool_gives_the_host_the_views_payload_and_the_models_text():
    from fastmcp import Client

    async with Client(_server({"big_table": PAGE})) as client:
        result = await client.call_tool("big_table", {"n": 1})

    assert result.structured_content == FOR_THE_VIEW
    assert [block.text for block in result.content] == [json.dumps(FOR_THE_MODEL)]


async def test_a_served_tool_draws_a_prefab_view_from_the_views_payload_and_keeps_the_models_text():
    from fastmcp import Client

    view = PrefabView(render=_rows, text=lambda output: f"{len(output['rows'])} rows drawn")
    async with Client(_server({"big_table": view})) as client:
        result = await client.call_tool("big_table", {"n": 1})

    assert "rows [1, 2]" in str(result.structured_content)
    assert [block.text for block in result.content] == [json.dumps(FOR_THE_MODEL)]


async def test_a_served_tool_with_one_payload_answers_as_before():
    from fastmcp import Client

    view = PrefabView(render=_rows, text=lambda output: f"{len(output['rows'])} rows drawn")
    async with Client(_server({"small_table": view})) as client:
        result = await client.call_tool("small_table", {"n": 1})

    assert "rows [1]" in str(result.structured_content) and [block.text for block in result.content] == ["1 rows drawn"]
