# Renaming the engine AcumenWright

Status: approved 2026-12-27 with decisions D1 to D9. The plan was written for the name KnowWright. KW-0 found a
consulting firm using it, and AcumenWright was chosen the same day (`name-check.md`). Only the name changed: the decisions
and tasks are the same, and the task ids keep their `KW`.

**Spelling.** The name is always written AcumenWright, with a capital A and a capital W. All-lowercase `acumenwright` appears
only where code needs it: the package, the import and addresses. No other spelling is used.

## Goal

Everything a person reads, installs or imports says AcumenWright: the GitHub repository, the PyPI package, the Python
package (`import acumenwright`), the README, the docs and the skills. Nothing that works today stops working on the day of
the change, except one install step in each product that uses this checkout, which needs a two-line edit.

## What a rehearsal showed (2026-12-27, in a throwaway copy, since removed)

It was run with the name `knowwright`. The new name changes nothing it tested. The steps, the code for the old import name
and the five failures are in `rehearsal.md`.

- Moving `src/rag_wright` to `src/acumenwright` and replacing the name in code, tests and current docs left 3,321 offline
  tests passing and 5 failing. Four of the 5 start separate processes, which may still have loaded the old copy; the
  fifth builds the package. All five have to pass in KW-2.
- **Old imports keep working.** A small `rag_wright` package can hand back the new modules themselves. `rag_wright.api`
  is then the same module as `acumenwright.api`, with the same classes, so old and new imports can be mixed, a test that
  patches the old path reaches the new code, and data saved with an old class path still loads.
- **Both products load the same either way.** TexWright: 3,192 of its tests are found with either name. RuleWright:
  1,573, with 5 test files failing to load under both names, because they use engine names removed earlier. This shows
  that their imports work, not that their tests pass; each product still has to run its own.
- **The install is what breaks.** Both products, and RuleWright-reference, install the engine from this folder under the
  name `rag-wright`. Once the package here is called `acumenwright`, `uv` stops with "Package metadata name `acumenwright`
  does not match given name `rag-wright`". The fix is two lines in the product's `pyproject.toml`.

## Decisions (approved 2026-12-27)

| # | Question | Recommendation | Why |
|---|---|---|---|
| D1 | Release what is on `main` first? | Yes: `rag-wright` 0.27.0 now, then the rename as `acumenwright` 0.28.0 | 0.27.0 already changes how ingestion behaves (rules enforced, clean re-ingests). If a product breaks, it should be clear which of the two changes did it |
| D2 | How long does `import rag_wright` keep working? | Until 1.0, with a deprecation warning | It costs one small file. Dropping it needs a release that says so |
| D3 | What happens to `rag-wright` on PyPI? | One last version, 0.28.0, that holds only the old import name and installs `acumenwright`. Never deleted | Deleting it would break existing installs and could let someone else take the name |
| D4 | The address in every ontology file, `https://ragwright.local/ontology/engine#` | New files use `https://acumenwright.local/ontology/engine#`; the engine reads both, with no end date | It is only an identifier, not a real web page. People type it in their own files, so new users should see the new name and old files must keep working |
| D5 | Capability ids, `urn:air:dreamai.io:rag_wright:<name>` | Written with `acumenwright`; an old id is still accepted wherever an id is looked up | The ids are how others discover a capability, so they are cheapest to change now, before there are outside users |
| D6 | Names saved in customers' data or read by other programs | Keep the old text | See "What keeps the old name" |
| D7 | The folder on this computer, `/Users/farhan/work/RAG_Wright` | Keep it | Three products, their skill links, TexWright's deploy script and Claude's memory all use the path, and no user of the engine sees it |
| D8 | Old records: decision records, archive, changelog, finished plans | Leave as written, with one note in `docs/adr/README.md` | They say what was true then |
| D9 | `SPEC.md` and `CLAUDE.md` | Change the name only | `SPEC.md` needs your approval for any change |

**D3 as built (KW-3).** The last `rag-wright` holds no code, only the dependency and the same extras. `acumenwright`
carries the old import name itself, as the single file `rag_wright.py`: a product that depends on `acumenwright` alone needs
it too, and with the name in both packages, removing `rag-wright` took it from both (tried with pip and uv, ADR-0172).

For the migration guide (KW-5): the command that links the engine's skills has to be run with the new import name, and
`rag-wright` 0.27.0 must not stay installed beside `acumenwright`, since old imports would then load the old engine.

### What keeps the old name (D6)

Changing these would lose or orphan something already saved, and nobody using the engine reads them:

- the markers in saved agent runs (`rag_wright_attempt`, `rag_wright_moved_up` and similar), which a paused run looks
  for when it resumes;
- the keys under which a product's store holds large results and sandbox snapshots (`rag_wright`), the PostgreSQL schema
  of run records (`rag_wright_trajectories`) and the Valkey keys of live runs (`rag_wright:runs`), found in KW-2: under a
  new name, everything already saved would be out of reach;
- the extension name in saved run records (`io.dreamai.rag-wright`) and the PostgreSQL setting `ragwright.tenant`, which
  a product's own database rules may name;
- the salt that encrypts sign-in state for the MCP server: a new one would sign everyone out;
- the usage field in MCP replies (`rag-wright/usage`), which clients read;
- the Modal app `rag-wright-sandboxes`, where sandboxes may be running;
- the `RAG_...` environment variables, where RAG means retrieval-augmented generation;
- local containers, test databases and storage buckets.

A test lists each of these with its reason and fails on any other use of the old name in the code.

## Tasks

One at a time, each approved before the next. Each code task ends with a live run, then code review and simplification.

| Task | What | Done when |
|---|---|---|
| KW-0 | **Check the name is safe to use.** Search for other products with the name, trademarks (US, EU, UK, Pakistan) and free web addresses, and check PyPI, npm and GitHub again. This sends the name to search engines and registries, so it needs your yes. It is a search, not legal advice | Done 2026-12-27: KnowWright was in use, AcumenWright chosen |
| KW-1 | **Release `rag-wright` 0.27.0** (D1): finish its migration guide (it still has to say that each product needs `uv sync`, and which packages are missing without it; then drop its "not released yet" line), run the full offline suite and the live ingestion tests, and push when you say so. release-please then opens the release request from the commits since 0.26.0; you merge it | Done 2026-12-27: 0.27.0 is on PyPI |
| KW-2 | **Rename the code**: `src/acumenwright`, the old import name kept (D2), `examples`, `tests`, `scripts`, import rules, D4, D5, the test for D6. The engine finds its own version under either package name, because a product that has not reinstalled yet still has the old one | All offline tests and the live ingestion, agent and MCP tests pass; the import comparison with both products is repeated; an old ontology file and a run paused under the old name both work. Done 2026-12-27 (ADR-0172) |
| KW-3 | **Rename the packages**: `pyproject.toml`, the small `rag-wright` package (D3) with the same extras (`[apps]`, `[modal]` and the rest), and the release workflows, which build and publish both | In clean environments: `acumenwright` alone works; upgrading `rag-wright` 0.27.0 to 0.28.0 keeps old code running. Done 2026-12-28 |
| KW-4 | **Words**: `docs/domain-adaptation/authoring-capabilities.md` corrected (it leaves out the `agent` kind and calling agents by name); README and package description in the wording of `positioning.md` (Knowledge, Answers, Agents, Connection, Improvement), with the two product names taken out; docs, templates, `CLAUDE.md`, `SPEC.md`; the skill `using-the-rag-wright-engine` becomes `using-acumenwright`; the API reference and the code index rebuilt | The docs tests pass and no current page says RAG_Wright except to explain the change |
| KW-5 | **The migration guide and a message for each product**, for you to pass on | You have both messages |
| KW-6 | **Switch over** (below) | Both packages are on PyPI and install |
| KW-7 | **Article A1** under the new name, rewritten with its diagram from the new `positioning.md` (it still shows three parts): final text, humanizing pass, short versions | Ready for you to publish |

KW-2, KW-3 and KW-4 are built on a branch. TexWright runs from the files in this checkout, so a half-finished rename on
`main` would reach it at once.

## The switch-over (KW-6)

1. You rename the repository on GitHub: Settings, General, Repository name, `AcumenWright`. Old web links and `git`
   addresses redirect. We must never create another repository called `RAG_Wright`, because that would end the redirect.
2. You tell PyPI who may publish. For `acumenwright`, add a pending publisher (owner `fzaidi-dai`, repository
   `AcumenWright`, workflow `publish.yml`, environment `pypi`). For `rag-wright`, add the same publisher in its settings.
   A pending publisher does not reserve the name; the first upload does.
3. You check that the release token still covers the renamed repository.
4. I point this checkout at the new address and merge the branch into `main`. In the same sitting each product makes its
   edit, since its next `uv run` fails until then:

   ```toml
   dependencies = ["acumenwright[apps]>=0.28.0"]             # was rag-wright[apps]; keep your own extras
   [tool.uv.sources]
   acumenwright = { path = "../RAG_Wright", editable = true } # was rag-wright; the folder is the same
   ```

   Imports can change later, at the product's own pace. The products' links to the engine's skills keep working too, through
   the link the checkout keeps at `src/rag_wright/.agents`, except the one skill that is renamed. TexWright's deploy
   script copies `src/rag_wright` and must copy `src/acumenwright`. The messages in this folder list each product's steps. TexWright and RuleWright also ask for the version of `rag-wright` by name
   (`tests/test_phase0_guards.py`, `scripts/engine_state.py`), which has to become `acumenwright`.
5. You approve the push, then merge the release request. `acumenwright` is published first, then `rag-wright` 0.28.0,
   which needs it.
6. I install both from PyPI in clean environments and run the quickstart.

**If something goes wrong:** before step 5 everything can be undone, by reverting the merge and renaming the repository
back. After step 5 a version on PyPI cannot be replaced, so a mistake is fixed with 0.28.1. `rag-wright` 0.27.0 stays
installable throughout.

## Risks

| Risk | What we do about it |
|---|---|
| Someone takes `acumenwright` on PyPI before we publish | Checked free on 2026-12-27, and checked again before step 1. If you want it held sooner, KW-0 can end with you publishing an empty 0.0.1 |
| A product is broken between the merge and its edit | Both are done in one sitting; the edit is two lines and is written out in the message |
| The old and new import names load two copies of the engine | The old name returns the new module itself; a test checks this for every module |
| Something saved under the old name stops loading | The D6 list, and live tests that open an old ontology file, a paused run and a saved run record |
| The name turns out to be someone's trademark | KW-0 comes first, before anything is renamed |
