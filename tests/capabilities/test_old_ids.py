"""KW-2 (D5): capability ids are written with `acumenwright`; an old id is still accepted."""
from __future__ import annotations

import json

import pytest

from acumenwright.capabilities.ard import current_id, write_manifest
from acumenwright.capabilities.manifests import author

OLD, NEW = "urn:air:dreamai.io:rag_wright:", "urn:air:dreamai.io:acumenwright:"


def test_an_id_is_written_with_the_new_name():
    assert author("generation").envelope.identifier == NEW + "generation"


@pytest.mark.parametrize("given, expected", [
    (OLD + "generation", NEW + "generation"), (NEW + "generation", NEW + "generation"),
    ("urn:air:example.org:rag_wright:generation", "urn:air:example.org:rag_wright:generation")])
def test_an_old_id_becomes_the_new_one_and_no_other_changes(given, expected):
    assert current_id(given) == expected


def test_a_manifest_with_an_old_id_is_accepted_and_written_with_the_new_one(tmp_path):
    entry = author("generation")
    entry.envelope.identifier = entry.envelope.trust_manifest.identity = OLD + "generation"
    written = json.loads(write_manifest(entry, root=tmp_path).read_text())
    assert written["envelope"]["identifier"] == NEW + "generation"
    assert OLD not in json.dumps(written)
