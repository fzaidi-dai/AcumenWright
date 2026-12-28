# For TexWright: the engine is now AcumenWright. Make these edits now

To pass on at step 4 of the switch-over, right after the engine's `main` takes the rename. Looked up in the TexWright
repository on 2026-12-28, read-only. The full guide is the engine's `docs/specs/public-surface/migration-0.28.0.md`.

**What happened.** The engine in `../RAG_Wright` (the folder keeps its name) is now the package `acumenwright`, and its
code is in `src/acumenwright`. Until step 1 below is done, every `uv run` here stops with "Package metadata name
`acumenwright` does not match given name `rag-wright`". Nothing about how the engine behaves has changed.

**What you do not need to touch now.** Your 676 `rag_wright` import lines. `import rag_wright.x` gives the module
`acumenwright.x` itself, with a deprecation warning, until 1.0.

## Do these now, in this order

1. **`pyproject.toml`**, lines 28 and 43:

   ```toml
   "acumenwright[apps]>=0.28.0",                              # was rag-wright[apps]>=0.24.0
   acumenwright = { path = "../RAG_Wright", editable = true }  # was rag-wright; the folder is the same
   ```

   then `uv lock` and `uv sync`. The floor is 0.28.0 because no earlier `acumenwright` will ever exist. The checkout says
   0.27.0 until the release; `uv` does not check a floor against an editable checkout, so the lock resolves (tried).
2. **`src/texwright/pack/ingestion/provenance.py`, line 45**: `_of('rag-wright')` now finds no package, and the function
   catches that and returns `unknown`. So every record written from now on would be stamped `rag-wright unknown`, and
   `tests/pack/ingestion/test_provenance.py` would still pass. Ask for `acumenwright`. Whether the text in the stamp
   also changes to `acumenwright <v>` is yours to decide; if it does, line 20 of that test changes with it.
3. **`scripts/modal_app.py`, line 141**: it copies `src/rag_wright`, which now holds only a link for skills, not the code. Copy `src/acumenwright`, and
   the file `src/rag_wright.py` as well for as long as you import the old name. Line 188 imports `rag_wright` to check the
   image and still works. Without this the image is built without the engine, and that check fails.
4. **`scripts/link_engine_skills.sh`, line 7, and `scripts/refresh_graphs.sh`, line 32**: both find the engine through
   `rag_wright.__file__`, which is now the single file `src/rag_wright.py`. Import `acumenwright` there. Otherwise the
   link script finds no skills to link, and the graph script indexes the engine's whole `src` folder.
5. **`.claude/skills/`**: 15 of your 16 links to the engine's skills keep working, because the engine's checkout keeps
   a link at `src/rag_wright/.agents` for them. One is broken: `using-the-rag-wright-engine`, which is now
   `using-acumenwright`. Remove that link, run the link script from step 4 (it also links the new Google Cloud
   skill), and change the name where `CLAUDE.md` or your own skills mention it.
6. **Tests that name the package**:
   - `tests/test_phase0_guards.py`: line 245 asks for the version of `rag-wright`, and line 457 looks for a requirement
     of that name. Both become `acumenwright`. The floor check passes as it is: it compares 0.28 with the snapshot's
     0.24.
   - `tests/test_deploy.py`: line 263 reads `uv.lock` for `name = "rag-wright"`, and lines 278 and 279 expect
     `src/rag_wright` in the deployment. They follow steps 1 and 3.
7. **Check**: `uv run python -c "import acumenwright.api, importlib.metadata as m; print(m.version('acumenwright'))"`,
   then your tests, then one build of the deploy image.

## Later, at your own pace

- The imports, and the module paths written as text: `PUBLIC_TIERS` in `tests/test_phase0_guards.py`, the keys of
  `tests/engine_surface.json`, and `monkeypatch.setattr("rag_wright.api...")` in two test files. One replacement of
  `rag_wright` by `acumenwright`, in one change. A type checker cannot follow the old name, so this also gives you back
  its checks.
- `CLAUDE.md`, line 100, names `src/rag_wright/packs/reference_seam.py`.
- The engine's repository is now `github.com/fzaidi-dai/AcumenWright`. Old links redirect.

## Nothing to do

Saved runs, run records and their PostgreSQL schema, the `RAG_...` variables and your ontology files all work as they are.
We found no place where you compare a whole capability id or name an engine-built MCP server.
