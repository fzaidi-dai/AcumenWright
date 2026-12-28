"""KW-2 (D6): where the engine's code still says its old name, and why. Each of these is saved in a customer's data or
read by another program, so a new text would lose or orphan it. Any other use of the old name fails here."""
from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_CODE = (".py", ".html", ".ttl", ".sh", ".json")
_OLD = re.compile(r"[\w./:@-]*rag[_-]?wright[\w./:@#-]*", re.IGNORECASE)

KEPT = {
    # saved in an agent run's checkpoint; a paused run looks for them when it resumes
    "rag_wright_attempt": "marks a member's attempt",
    "rag_wright_moved_up": "marks a task that moved up a cascade",
    "rag_wright_returned": "marks a vote's returned answer",
    "rag_wright_graded": "marks a graded report",
    "rag_wright_stopped": "marks a step that was stopped",
    "rag_wright_run_thread": "the thread a run inside a run belongs to",
    "rag_wright_run_caller": "the call that started it",
    # keys in a product's stores
    "rag_wright": "the first part of the store keys for held results and sandbox snapshots",
    "rag_wright:runs": "the Valkey keys by which servers of both versions see each other's live runs",
    "rag_wright_trajectories": "the PostgreSQL schema that holds run records",
    "ragwright.tenant": "the PostgreSQL setting a product's own row rules may name",
    "io.dreamai.rag-wright": "the engine's part of a saved run record",
    # read by other programs
    "rag-wright-mcp-oauth-state": "the salt of saved sign-in state; another one signs everyone out",
    "rag-wright/usage": "the usage field MCP clients read",
    "rag-wright-sandboxes": "the Modal app in which sandboxes may be running",
    # what the engine still accepts
    "https://ragwright.local/ontology/engine#": "the old address in ontology files (D4)",
    "urn:air:dreamai.io:rag_wright:": "old capability ids (D5)",
    "rag-wright": "the old package name, in an environment not reinstalled yet",
}


def _uses() -> dict[str, set[str]]:
    package = _ROOT / "src" / "acumenwright"
    files = [p for p in package.rglob("*") if p.suffix in _CODE] + [
        p for p in (_ROOT / "examples").rglob("*") if p.suffix in _CODE]
    assert len(files) > 200
    uses: dict[str, set[str]] = {}
    for path in files:
        for found in _OLD.findall(path.read_text(encoding="utf-8")):
            uses.setdefault(found.rstrip(".:") if found not in KEPT else found, set()).add(str(path.relative_to(_ROOT)))
    return uses


def test_the_old_name_is_only_where_it_must_stay():
    assert {name: sorted(where) for name, where in _uses().items() if name not in KEPT} == {}


def test_every_name_on_the_list_is_still_in_the_code():
    assert sorted(set(KEPT) - set(_uses())) == []


def test_the_old_folder_holds_only_the_link_the_products_skills_go_through():
    old = _ROOT / "src" / "rag_wright"
    assert sorted(p.name for p in old.iterdir() if p.name != "__pycache__") == [".agents"]
    assert (old / ".agents").resolve() == (_ROOT / "src" / "acumenwright" / ".agents").resolve()
