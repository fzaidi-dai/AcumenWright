# For TexWright: the engine becomes AcumenWright

Written 2026-12-28. Looked up in your repository on that day, read-only. The full guide is the engine's
`docs/specs/public-surface/migration-0.28.0.md`.

**When.** In one sitting that we will agree with you: the engine's branch is merged into `main`, and because you run from
that checkout, your next `uv run` fails until step 1 below is done. Nothing about how the engine behaves changes. Your 676
`rag_wright` import lines keep working, with a deprecation warning, until 1.0.

## In that sitting

1. **`pyproject.toml`** (lines 28 and 43):

   ```toml
   "acumenwright[apps]>=0.28.0",                              # was rag-wright[apps]>=0.24.0
   acumenwright = { path = "../RAG_Wright", editable = true }  # was rag-wright; the folder is the same
   ```

   then `uv lock` and `uv sync`. 0.28.0 is the first version under the new name. Until it is released the checkout
   still says 0.27.0; `uv` does not check a floor against an editable checkout, so the lock resolves. Your own guard
   in `tests/test_phase0_guards.py` compares the floor with the version the surface snapshot was taken from: if it
   objects, keep 0.24.0 until the release and raise it then.
2. **`scripts/modal_app.py`, line 141**: it copies `src/rag_wright`, which no longer exists. Copy `src/acumenwright`, and
   the file `src/rag_wright.py` as well for as long as you import the old name. Line 188 imports `rag_wright` to check the
   image and still works. Without this the deploy fails at the build.
3. **`scripts/link_engine_skills.sh`, line 7, and `scripts/refresh_graphs.sh`, line 32**: both find the engine through
   `rag_wright.__file__`, which is now the single file `src/rag_wright.py`. Import `acumenwright` there. Otherwise the
   skills link to nothing, and the graph script indexes the whole `src` folder.
4. **Your 16 links to the engine's skills** all point into `src/rag_wright` and will be broken. Remove them and run the
   link script again. The skill `using-the-rag-wright-engine` is now `using-acumenwright`.
5. **Tests that name the package**:
   - `tests/test_phase0_guards.py`: line 245 asks for the version of `rag-wright`, and lines 457 to 478 look for a
     requirement of that name. Both become `acumenwright`.
   - `tests/test_deploy.py`: line 263 reads `uv.lock` for `name = "rag-wright"`, and lines 278 and 279 expect
     `src/rag_wright` in the deployment. They follow steps 1 and 2.
   - `tests/pack/ingestion/test_provenance.py`, line 20, expects `rag-wright` inside `LOADER_VERSION`. If that text is
     built from the package's version by name, it needs the new name; what it should say in records you have already
     written is yours to decide.

## Later, at your own pace

- The imports, and the module paths written as text: `PUBLIC_TIERS` in `tests/test_phase0_guards.py`, the keys of
  `tests/engine_surface.json`, and `monkeypatch.setattr("rag_wright.api...")` in two test files. One replacement of
  `rag_wright` by `acumenwright`, in one change.
- `CLAUDE.md`, line 100, names `src/rag_wright/packs/reference_seam.py`.

## Nothing to do

Saved runs, run records and their PostgreSQL schema, the `RAG_...` variables and your ontology files all work as they are.
We found no place where you compare a whole capability id or name an engine-built MCP server.
