"""KW-2: the engine finds its own version under either package name: a product that has not reinstalled has the old one."""
from __future__ import annotations

from importlib.metadata import PackageNotFoundError

import pytest

import acumenwright


@pytest.mark.parametrize("installed, expected", [
    ({"acumenwright": "0.28.0", "rag-wright": "0.27.0"}, "0.28.0"), ({"rag-wright": "0.27.0"}, "0.27.0"), ({}, "unknown")])
def test_the_version_is_found(monkeypatch, installed, expected):
    def version(name):
        if name not in installed:
            raise PackageNotFoundError(name)
        return installed[name]

    monkeypatch.setattr(acumenwright, "version", version)
    assert acumenwright.engine_version() == expected


def test_this_environment_has_one():
    assert acumenwright.engine_version()[0].isdigit()
