# The rename rehearsal, for whoever does KW-2

Done 2026-12-27 in a throwaway worktree (since removed), with the name `knowwright`. The code below has the final name. It is
a starting point that worked, not finished code: KW-2 still writes tests first.

## The old import name

`src/rag_wright/__init__.py`, the only Python file left in that folder:

```python
"""The engine's old name: `import rag_wright.x` gives the module `acumenwright.x` itself."""
import importlib, importlib.abc, importlib.util, sys, warnings

class _Alias(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        if name.startswith("rag_wright."):
            real = importlib.util.find_spec("acumenwright" + name[len("rag_wright"):])
            if real is not None:
                return importlib.util.spec_from_loader(name, self, origin=real.origin,
                                                       is_package=real.submodule_search_locations is not None)
    def create_module(self, spec):
        return None
    def exec_module(self, module):
        sys.modules[module.__name__] = importlib.import_module("acumenwright" + module.__name__[len("rag_wright"):])
    def get_code(self, name):  # for `python -m rag_wright.x`
        real = "acumenwright" + name[len("rag_wright"):]
        return importlib.util.find_spec(real).loader.get_code(real)

sys.meta_path.insert(0, _Alias())
warnings.warn("rag_wright is now acumenwright", DeprecationWarning, stacklevel=2)
```

Checked with it, and each worth a test in KW-2:

- `rag_wright.api is acumenwright.api`, and a class imported by either path is the same class;
- `patch("rag_wright.api.open_workspace", ...)` reaches the new module;
- a pickle naming `rag_wright.store.seam.KgNode` loads as the new class;
- the module's own name and spec stay `acumenwright...`;
- `importlib.resources.files("rag_wright.harness")` finds the run view's page.

`src/rag_wright/.agents` is a symlink to `../acumenwright/.agents`, so the products' links to our skills keep working.

## The steps, in order

1. `git mv src/rag_wright src/acumenwright`.
2. Point every symlink in the repo that contains `rag_wright` at the new path (`git ls-files -s`, mode 120000). `sed`
   must skip symlinks: `sed -i ''` replaces a link with a copy of its file.
3. Replace `rag_wright` with `acumenwright` in all tracked text files **except** `docs/archive`, `docs/adr`, `docs/specs`,
   `CHANGELOG.md`, `uv.lock` and the new `src/rag_wright/`. Then put back the names that must stay (D6 in the plan);
   the rehearsal replaced those too.
4. Add the old-name package and its `.agents` link.

The packaging (`pyproject.toml`, the workflows, `release-please-config.json`) is KW-3 and was not rehearsed, beyond one
check: `uv` refuses to sync a product whose dependency is still called `rag-wright` once the package here has the new name.

## Results

3,321 offline tests passed and 5 failed. Settle these in KW-2:

| Test | What was seen |
|---|---|
| `tests/api/test_credits.py::test_TWO_PROCESSES_ON_ONE_SQLITE_FILE_NEVER_OVERDRAW` | starts processes; empty output |
| `tests/api/test_sqlite_stores_open_together.py::test_PROCESSES_THAT_OPEN_A_NEW_STORE_TOGETHER_ALL_SUCCEED` (`ledger` and `spend`) | the same |
| `tests/models/test_spend_caps.py::test_PARALLEL_CALLS_FROM_SEVERAL_PROCESSES_NEVER_PASS_A_CAP` | the same |
| `tests/arch/test_shipped_skills.py::test_the_release_build_ships_the_skills` | builds the package, whose settings still had the old folder |

The first four probably looked for the new name in the environment's editable install of the old one: the
rehearsal used the main checkout's `.venv` with `PYTHONPATH`. Not proven.

**Both products loaded alike under the old and the new name:** TexWright 3,192 tests; RuleWright 1,573, with 5 files failing
both ways because they import `guessed_an_identifier`, `chat_manager_tools` and `rag_wright.harness.interpreter`, which the
engine removed earlier (RuleWright's to fix; the user knows). To repeat it, read only, run each product's own
`.venv/bin/python -m pytest --collect-only -q -p no:cacheprovider tests` with `PYTHONDONTWRITEBYTECODE=1` and `PYTHONPATH`
set to the new `src`. Until they run `uv sync`, their environments lack packages the engine needs: `atif` in all three;
in RuleWright and RuleWright-reference also `simplemma`, `sqlglot` and `prefab_ui` (the last only for the `[apps]` extra).

**Where the engine looks up its own version** by the package name `rag-wright`: `src/rag_wright/evals/runner.py` and
`src/rag_wright/harness/trajectories.py`. In the products: TexWright `tests/test_phase0_guards.py`, RuleWright
`scripts/engine_state.py`.

## Running the whole offline suite quickly

Seven parallel parts, about a minute or two. Save it outside the repo and give it a folder for its logs:

```zsh
#!/bin/zsh
# usage: suite.sh <log folder> <tag>, from the repo root
S=$1; TAG=$2; export UV_NO_SYNC=1 HF_HUB_OFFLINE=1 PYTHONUNBUFFERED=1
a=(); b=(); c=(); d=(); n=0
for f in tests/harness/test_*.py; do case $((n++ % 4)) in 0) a+=$f;; 1) b+=$f;; 2) c+=$f;; 3) d+=$f;; esac; done
others=(${(f)"$(find tests -name 'test_*.py' -not -path 'tests/harness/*' | sort)"}); third=$(( ${#others} / 3 ))
part() { uv run pytest -q -p no:cacheprovider "${@:2}" > $S/$TAG-$1.log 2>&1; echo "part $1 exit $? $(tail -1 $S/$TAG-$1.log)"; }
part h1 $a & part h2 $b & part h3 $c & part h4 $d &
part o1 ${others[1,$third]} & part o2 ${others[$((third+1)),$((2*third))]} & part o3 ${others[$((2*third+1)),-1]} &
wait; echo ALL-DONE
```

Live tests need `docker start arcadedb-ragwright`, `uv run --env-file .env`, network access, and Langfuse up before any
paid call. To run parts of them at the same time, give each part its own ArcadeDB server (another container, chosen with
`ARCADEDB_PORT`): after each live test, `tests/conftest.py` drops every test database that appeared while it ran, another
part's included.
