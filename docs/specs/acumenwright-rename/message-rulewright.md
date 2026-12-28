# For RuleWright and RuleWright-reference: the engine becomes AcumenWright

Written 2026-12-28. Looked up in both repositories on that day, read-only. The full guide is the engine's
`docs/specs/public-surface/migration-0.28.0.md`.

**When.** In one sitting that we will agree with you: the engine's branch is merged into `main`, and because both
repositories run from that checkout, the next `uv run` in each fails until its step 1 is done. Nothing about how the
engine behaves changes. Your `rag_wright` imports (593 lines in RuleWright, 606 in RuleWright-reference) keep working,
with a deprecation warning, until 1.0.

## RuleWright, in that sitting

1. **`pyproject.toml`** (lines 59 and 124):

   ```toml
   "acumenwright[modal]>=0.28.0",                             # was rag-wright[modal]>=0.16.0
   acumenwright = { path = "../RAG_Wright", editable = true }  # was rag-wright; the folder is the same
   ```

   then `uv lock` and `uv sync`. 0.28.0 is the first version under the new name; `uv` does not check a floor against
   an editable checkout, so the lock resolves before the release. Your lock was last made with 0.16.0, so read what changes in it, with the migration guides since then.
2. **`tests/test_environment.py`**, lines 50, 58 and 76, look for `rag-wright` in the dependencies, in the sources and in
   `uv.lock`. **`scripts/engine_state.py`**, line 188, asks for the version of `rag-wright`. All become `acumenwright`.
3. **Your links to the engine's skills** keep working, because the engine's checkout keeps a link at
   `src/rag_wright/.agents` for them, except `using-the-rag-wright-engine`, which is now `using-acumenwright`. Remove
   that link and link again with the command in the engine's `docs/installation.md`.
4. **`tests/test_our_pack_is_registered.py`, line 37**, looks for `rag_wright.packs` in the registered implementations.
   It will pass whatever is registered, because the engine's paths now start with `acumenwright`. Look for
   `acumenwright.packs` so that it still tests something.

## RuleWright-reference, in that sitting

1. **`pyproject.toml`** (lines 7 and 25): `"acumenwright>=0.28.0"` and
   `acumenwright = { path = "../RAG_Wright", editable = true }`, then `uv lock` and `uv sync`.
2. **`tests/capabilities/test_manifests_reference_pack.py`, line 76**, expects each capability id to be
   `urn:air:dreamai.io:rag_wright:<slug>`. Ids are now written `urn:air:dreamai.io:acumenwright:<slug>`, so this test
   fails until it expects the new one.

## Later, at your own pace

- The imports, and the module paths written as text: the `monkeypatch.setattr("rag_wright...")` calls in both
  repositories, and the engine modules named in `tests/test_engine_api_boundary.py`. One replacement of `rag_wright` by
  `acumenwright`, in one change.

## Nothing to do

- **Your own MCP server names** (`rag-wright-relational-qa`, `rag-wright-compliance` and the other two) are yours. Only
  the names the engine gives a server when none is passed have changed.
- **Your own ontology address** `https://ragwright.local/ontology/contract-bridge#` is not touched: the engine rewrites
  only its own, `.../ontology/engine#`, and still reads the old one.
- Saved runs, run records and the `RAG_...` variables work as they are.

RuleWright has 5 test files that already fail to load, because they use engine names removed in earlier releases. The
rename neither causes nor fixes that.
