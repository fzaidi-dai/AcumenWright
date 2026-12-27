"""KW-2 (D2): `import rag_wright` keeps working until 1.0. The old name gives the new modules themselves, never a second
copy, so old and new imports can be mixed. Each check of a fresh import runs in a process of its own."""
from __future__ import annotations

import subprocess
import sys

ALL_MODULES = """
import importlib, pkgutil, warnings
warnings.simplefilter("ignore")
import acumenwright
names = [m.name for m in pkgutil.walk_packages(acumenwright.__path__, "acumenwright.", onerror=lambda name: None)]
checked, needs_an_extra = 0, []
for name in names:
    old = "rag_wright" + name[len("acumenwright"):]
    try:
        new = importlib.import_module(name)
    except ImportError:  # an optional extra this environment does not have
        needs_an_extra.append(name)
        continue
    assert importlib.import_module(old) is new, old
    assert new.__name__ == name and new.__spec__.name == name, (new.__name__, new.__spec__.name)
    checked += 1
assert checked > 150, (checked, needs_an_extra)
"""


def _run(code: str, *options: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *options, "-c", code], capture_output=True, text=True, timeout=120)


def _passes(code: str) -> None:
    done = _run(code)
    assert done.returncode == 0, done.stderr[-3000:]


def test_every_module_is_the_same_module_under_both_names():
    _passes(ALL_MODULES)


def test_an_old_import_made_first_gives_the_new_module_and_its_classes():
    _passes("from rag_wright.store.seam import KgNode as Old\n"
            "from rag_wright import harness\n"
            "import acumenwright.harness\n"
            "from acumenwright.store.seam import KgNode as New\n"
            "assert Old is New and harness is acumenwright.harness")


def test_a_patch_on_the_old_path_reaches_the_new_code():
    _passes("from unittest.mock import patch\n"
            "import acumenwright.api\n"
            "with patch('rag_wright.api.open_workspace', 'patched'):\n"
            "    assert acumenwright.api.open_workspace == 'patched'\n"
            "assert acumenwright.api.open_workspace != 'patched'")


def test_what_was_pickled_under_the_old_name_loads_as_the_new_class():
    _passes("import pickle\n"
            "from acumenwright.store.seam import KgNode\n"
            "new = pickle.dumps(KgNode('T', 'k', {'k': 1}), protocol=0)\n"
            "old = new.replace(b'acumenwright.store.seam', b'rag_wright.store.seam')\n"
            "assert old != new and pickle.loads(old) == KgNode('T', 'k', {'k': 1})")


def test_a_checkpoint_that_names_an_old_class_loads_as_the_new_one():
    _passes("import ormsgpack\n"
            "from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer\n"
            "from acumenwright.store.seam import KgNode\n"
            "serde = JsonPlusSerializer()\n"
            "kind, new = serde.dumps_typed(KgNode('T', 'k', {'k': 1}))\n"
            "def old_name(code, data):\n"
            "    parts = ormsgpack.unpackb(data)\n"
            "    parts[0] = parts[0].replace('acumenwright', 'rag_wright')\n"
            "    return ormsgpack.Ext(code, ormsgpack.packb(parts))\n"
            "old = ormsgpack.packb(ormsgpack.unpackb(new, ext_hook=old_name))\n"
            "assert b'rag_wright.store.seam' in old and b'acumenwright' not in old\n"
            "assert serde.loads_typed((kind, old)) == KgNode('T', 'k', {'k': 1})")


def test_package_files_are_found_by_the_old_name():
    _passes("from importlib.resources import files\n"
            "assert files('rag_wright.harness').joinpath('views/run.html').is_file()")


def test_a_module_runs_by_its_old_name():
    done = subprocess.run([sys.executable, "-m", "rag_wright.store.seam"], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-3000:]


def test_a_name_the_engine_does_not_have_is_an_ordinary_import_error():
    done = _run("import rag_wright.no_such_module")
    assert done.returncode == 1 and "No module named 'rag_wright.no_such_module'" in done.stderr


def test_the_old_name_warns_once_and_says_what_to_import():
    done = _run("import rag_wright.store.seam\nimport rag_wright.api", "-W", "always::DeprecationWarning")
    assert done.stderr.count("DeprecationWarning: `rag_wright` is now `acumenwright`") == 1, done.stderr[-3000:]
    assert "<string>:1:" in done.stderr  # it points at the import, not at the engine


def test_the_new_name_never_loads_the_old_one():
    _passes("import sys, acumenwright.api, acumenwright.pack_sdk, acumenwright.harness\n"
            "assert not [m for m in sys.modules if m.split('.')[0] == 'rag_wright']")
