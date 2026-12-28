# Migrating to 0.28.0: the engine is AcumenWright

For a product building on the engine. Written 2026-12-28, from the branch that holds the rename. Nothing about how the
engine behaves changes in this release: only its name does. The package is `acumenwright`, the import is `acumenwright`,
and the repository becomes `AcumenWright`.

**Old imports keep working.** `import rag_wright.api` gives the module `acumenwright.api` itself, with a deprecation
warning, until 1.0. So the work below is small, and most of it is about the package's name and the folder its code is in,
not about your imports.

## 1. What you must change when you take this version

A product that installs the engine editable from a checkout takes this version the moment `main` has it. Its next `uv run`
stops with "Package metadata name `acumenwright` does not match given name `rag-wright`" until the first step is done.

| What | Why | What to do |
|---|---|---|
| **The dependency and its source, in `pyproject.toml`** | the package has a new name | `"acumenwright[<your extras>]>=0.28.0"` in place of `"rag-wright[...]>=..."`, and `acumenwright = { path = "../RAG_Wright", editable = true }` in place of the `rag-wright` line (the folder is the same). Then `uv lock` and `uv sync`. `0.28.0` is the first version under this name. Until it is released the checkout still says `0.27.0`; `uv` does not check a floor against an editable checkout (tried), so the lock resolves either way |
| **Anything that asks for the package by name** | `importlib.metadata.version("rag-wright")` raises `PackageNotFoundError`; a test that reads `pyproject.toml` or `uv.lock` for `rag-wright` finds nothing | Ask for `acumenwright` |
| **Anything that finds the engine's files through the old import** | `rag_wright.__file__` is now the one file `src/rag_wright.py`, so its folder is `src/`, not the package | Use `acumenwright.__file__` |
| **Anything that names the folder `src/rag_wright`** | the code is in `src/acumenwright`; the old import is the file `src/rag_wright.py` beside it. The checkout still has a folder `src/rag_wright`, but it holds only the link for skills | A deploy script that copies the engine copies `src/acumenwright`, and `src/rag_wright.py` too for as long as you import the old name |
| **Your links to the engine's skills** | with an editable checkout they keep working, because the checkout keeps a link at `src/rag_wright/.agents` for them; only the renamed skill's link breaks. Installed from PyPI, the old folder is gone and all of them break | Link again with the command in the engine's `docs/installation.md` (it imports `acumenwright`), and remove the broken link `using-the-rag-wright-engine` |
| **The skill `using-the-rag-wright-engine`** | it is now `using-acumenwright` | Change the name where your `CLAUDE.md` or your own skills mention it |

From PyPI instead of a checkout: `uv remove rag-wright` and `uv add acumenwright`. If you only upgrade, `rag-wright`
0.28.0 installs `acumenwright` for you; it holds no code of its own and is the last version of that name. Do not keep
`rag-wright` 0.27.0 or earlier installed beside `acumenwright`: old imports would then load the old engine.

## 2. What changes with no code change of yours

| Change | Who is affected | What to do |
|---|---|---|
| **The MCP servers the engine builds are named `acumenwright-<slug>`** (and `acumenwright-capabilities`), where you gave no `name=` | A client or a config that names such a server | Use the new name, or pass your own `name=` |
| **Capability ids are written `urn:air:dreamai.io:acumenwright:<slug>`.** An old id is still accepted wherever an id is looked up | Code or a test that compares a whole id with a string | Compare with the new id |
| **New ontology files are written with the address `https://acumenwright.local/ontology/engine#`.** Files with the old address are read as before, with no end date | Code that reads an ontology file with `rdflib` directly, not `read_pack`: it sees the old address in an old file and the new one in a new file | Read through `read_pack`. Your own addresses, even ones under `ragwright.local`, are not touched |
| **The old import warns**: `rag_wright is now acumenwright` (`DeprecationWarning`) | A test run that turns warnings into errors | Move the imports (section 4), or let this one warning through |

## 3. What does not change

- **Imports of the old name**, including a mix of old and new in one process: both give the same modules and the same
  classes. A test that patches `"rag_wright.api.kg_write"` reaches the real function.
- **Everything already saved**: paused agent runs, run records, held results, sandbox snapshots, sign-in state. The names
  they are stored under keep their old text on purpose: the markers in saved runs (`rag_wright_attempt` and similar), the
  PostgreSQL schema `rag_wright_trajectories`, the setting `ragwright.tenant`, the Valkey keys `rag_wright:runs`, the
  extension `io.dreamai.rag-wright` in run records, and the usage field `rag-wright/usage` in MCP replies.
- **The `RAG_...` environment variables.** RAG there means retrieval-augmented generation.
- **Old ontology files and old capability ids**, as section 2 says.
- **Web links and `git` addresses of the repository**: GitHub redirects the old ones.

## 4. Moving your imports, when you choose to

Nothing forces it before 1.0. When you do it, it is a replacement of `rag_wright` by `acumenwright` in three places:
import lines; module paths written as text (a `monkeypatch.setattr("rag_wright.api...")`, an `impl_ref`, a list of the
public tiers in a guard test); and any saved snapshot of the engine's public names. Do it in one change and run your
tests. A type checker cannot follow the old name, since those modules exist only when the program runs, so moving the
imports also gives you back its checks.

## 5. Checking it

1. `uv lock` and `uv sync`, then `uv run python -c "import acumenwright.api, importlib.metadata as m; print(m.version('acumenwright'))"`.
2. Your tests.
3. Your deploy, if it copies the engine's source: build it once.
