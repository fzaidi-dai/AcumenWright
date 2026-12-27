"""KW-3: the engine's package is `acumenwright`, and a last `rag-wright` holds nothing but the dependency on it, so
upgrading the old package brings the engine under its new name. The two own no file in common: with one in both, removing
`rag-wright` after an upgrade took `import rag_wright` away from `acumenwright` too, and pip and uv differ in the order they
remove and install."""
from __future__ import annotations

import re
import subprocess
import tomllib
import zipfile
from email.parser import Parser
from pathlib import Path

import pytest
from packaging.requirements import Requirement

_ROOT = Path(__file__).resolve().parents[2]
_OLD = _ROOT / "packages" / "rag-wright"


def _project(folder: Path) -> dict:
    return tomllib.loads((folder / "pyproject.toml").read_text(encoding="utf-8"))["project"]


@pytest.fixture(scope="module")
def wheels(tmp_path_factory) -> dict[str, zipfile.ZipFile]:
    """Both packages, built offline the way publish.yml builds them."""
    out = tmp_path_factory.mktemp("dist")
    for folder in (_ROOT, _OLD):
        subprocess.run(["uv", "build", "--offline", "--out-dir", str(out), str(folder)], cwd=_ROOT, check=True,
                       capture_output=True)
    return {path.name.split("-")[0]: zipfile.ZipFile(path) for path in out.glob("*.whl")}


def _files(wheel: zipfile.ZipFile) -> set[str]:
    return {name for name in wheel.namelist() if ".dist-info/" not in name}


def test_the_engines_package_carries_the_old_import_name(wheels):
    names = _files(wheels["acumenwright"])
    assert {name.split("/")[0] for name in names} == {"acumenwright", "rag_wright.py"}


def test_the_old_package_holds_no_file_of_its_own(wheels):
    assert _files(wheels["rag_wright"]) == set()


def test_the_old_package_brings_the_new_one_and_stops_before_the_old_import_name_goes(wheels):
    (metadata,) = [n for n in wheels["rag_wright"].namelist() if n.endswith("METADATA")]
    head = Parser().parsestr(wheels["rag_wright"].read(metadata).decode())
    (plain,) = [r for r in map(Requirement, head.get_all("Requires-Dist")) if r.marker is None]
    assert plain.name == "acumenwright" and not plain.extras
    assert "0.28.0" in plain.specifier and "0.29.3" in plain.specifier
    assert "0.27.0" not in plain.specifier and "1.0.0" not in plain.specifier
    assert head["Version"] == "0.28.0"


def test_each_extra_of_the_old_package_is_the_same_extra_of_the_new_one():
    engine, old = _project(_ROOT)["optional-dependencies"], _project(_OLD)["optional-dependencies"]
    assert set(old) == set(engine)
    for extra, requires in old.items():
        (requirement,) = map(Requirement, requires)
        assert (requirement.name, requirement.extras) == ("acumenwright", {extra})


def test_the_release_publishes_the_engine_first_and_the_old_package_once():
    text = (_ROOT / ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
    engine, old = text.split("\n  old-name:\n")
    assert "pypi.org/p/acumenwright" in engine and "run: uv build --out-dir dist\n" in engine
    assert "needs: engine" in old and "pypi.org/p/rag-wright" in old
    assert "uv build packages/rag-wright --out-dir dist" in old
    assert re.search(r"skip-existing: true", old) and "skip-existing" not in engine
