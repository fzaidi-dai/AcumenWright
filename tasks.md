# tasks.md: AcumenWright live ledger

Where the work is now, what comes next, and what waits. Each workstream keeps its own plan and ledger under
`docs/specs/<name>/`, and `plan.md` lists them all. Finished work is not listed here: see "Where the history is".

## Now (2026-12-28)

- **Last approved:** KW-5, the migration guide and the products' messages (2026-12-28).
- **In progress: KW-6, the switch-over.** Steps 1 to 4 are done (2026-12-28): the repository is `AcumenWright` on GitHub, PyPI has the
  publishers, the release token is checked, and the branch `acumenwright` is merged into `main` (not pushed). TexWright has its message
  (`docs/specs/acumenwright-rename/message-texwright.md`); RuleWright and RuleWright-reference make their edit later, and fail on `uv run` until then.
  **Next: step 5**, the push and the release of 0.28.0, when the user asks; then step 6, installing both from PyPI.
- **Also done (2026-12-28):** the Google Cloud deployment recipe, GD-1 to GD-6
  (`docs/specs/gcp-deployment/plan.md`), built early because the Google Cloud credits end on 2026-12-31.
- **Last release:** 0.27.0 (2026-12-27).

## The active workstream: renaming the engine AcumenWright

Plan, with decisions D1 to D9 approved: `docs/specs/acumenwright-rename/plan.md`. What the rehearsal did, with its code:
`docs/specs/acumenwright-rename/rehearsal.md`. One task at a time, each approved before the next.

| Task | What | Status |
|---|---|---|
| KW-0 | Choose a name that is safe to use, and say what the engine is | done 2026-12-27 |
| KW-1 | Release `rag-wright` 0.27.0: finish `docs/specs/public-surface/migration-0.27.0.md`, run the tests, push when told to; the user merges the release | done 2026-12-27 |
| KW-2 | Rename the code, the old import name kept (on a branch) | done 2026-12-27 |
| KW-3 | Rename the packages; a last small `rag-wright` that installs the new one (same branch) | done 2026-12-28 |
| KW-4 | Rename the words: README, docs, skills, `SPEC.md`, `CLAUDE.md` (same branch) | done 2026-12-28 |
| KW-5 | The migration guide, and a message for each product | done 2026-12-28 |
| KW-6 | Switch over: GitHub, PyPI, the products' two-line edit, release 0.28.0 | in-progress (steps 1 to 4 done) |
| KW-7 | Article A1 rewritten under the new name | todo |

**After it:** the articles and videos in `docs/specs/content-roadmap/topics.md`, in the order agreed there. Ask before
starting each.

## Waiting, not to be raised until their time

| Id | What | Waits for |
|---|---|---|
| PS-112 | `GoldSet` should refuse a field it does not know: TexWright's `tests/evals/test_dossier_live.py` gave it `provenance`, which belongs to `GoldItem`, and nothing complained. Accepted when such a call raises an error naming the field, and gold from CSV, XLSX and JSONL still loads. Needs a migration note | TexWright's one-line fix |
| PS-119 | Take quickjs-rs 0.4.0 or later and remove `naming_its_limit` from `src/acumenwright/harness/quickjs.py` (PS-115). It will also need a newer `deepagents` (langchain-quickjs 0.4.3 needs 0.7.53 or later; we have 0.7.15), so check the harness against it. Accepted when PS-115's tests pass without the workaround, a real deadlock is still called one, and the full suite passes | a `langchain-quickjs` release that allows it |
| PS-122 | In the quickstart, "Who supplied batch B-2002?" once gave the right text (the sources do not say) but was marked as answered, not abstained. Seen once, 2026-12. Ask it many times, then fix what causes it. Accepted when the text and the mark agree on every repeat | the user's word |
| PS-124 | The quickstart's answer once said that batch B-2002 failed its tensile test, and then that the evidence does not show it. Both citations were from the summer report's "Actions" section, none from "Results". Seen twice, 2026-12-27: on 0.27.0 from PyPI and on the renamed package. Ask it many times, check whether the "Results" passage reaches the model, then fix the cause. Accepted when no repeat contradicts itself | the user's word |
| PS-123 | Seven older lint errors in `tests/models/test_seam_stream.py` and `tests/models/test_tracing.py`. Accepted when ruff passes on both | the user's word |
| PS-125 | Five live tests in `tests/harness/test_harness_cascade_vote_live.py`, `test_harness_cascade_tries_live.py` and `test_harness_vote_live.py` expect the models to disagree or to make a certain mistake, so they fail about half the time (10 of 15 runs on `main`, 7 of 15 on the renamed code, 2026-12-27). Give them scripted worker answers and keep only the judge live. Accepted when each passes 5 of 5 | the user's word |
| EV-7 | Human labels from a Langfuse annotation queue into a gold set, with an agreement report (`docs/specs/evals/plan.md`) | optional |
| MR-5, Part D | The full model-routing benchmark runs, and learned routing (`docs/specs/model-routing/plan.md`) | parked by the user |
| DOC-3 | A user interface template for products | parked until TexWright and RuleWright share their front-end experience |

## Where the history is

| Period | Where |
|---|---|
| December 2026, to the 27th: PS-99 to PS-121, chat views, MCP, agents, worker patterns, ATIF, evals from failed runs, the ontology's rules | `docs/archive/misc/tasks-ledger-2026-12.md` |
| July to December 2026: T1 to T59 and the CU, CLS, DEON, ING, PS and EV series | `docs/archive/misc/tasks-ledger-2026-07-to-2026-12.md` |
| What each release changed | `CHANGELOG.md`, and a migration guide for each under `docs/specs/public-surface/` |
