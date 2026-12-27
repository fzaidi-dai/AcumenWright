"""The engine's old name (D2 of `docs/specs/acumenwright-rename/plan.md`): `import rag_wright.x` gives the module
`acumenwright.x` itself, not a second copy. It stays until 1.0; new code imports `acumenwright`.

It is one file, not a folder, so that it shares no path with `rag-wright` 0.27.0 and earlier: removing or upgrading that
package leaves this file in place (ADR-0172)."""
from __future__ import annotations

import importlib
import importlib.abc
import importlib.util
import sys
import warnings


__path__: list[str] = []  # lets `import rag_wright.x` ask the finder below


def _new_name(old: str) -> str:
    return "acumenwright" + old[len("rag_wright"):]


class _OldName(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Finds `rag_wright.x` and loads it as `acumenwright.x`."""

    def find_spec(self, name, path=None, target=None):
        if not name.startswith("rag_wright."):
            return None
        new = importlib.util.find_spec(_new_name(name))
        if new is None:
            return None
        return importlib.util.spec_from_loader(name, self, origin=new.origin,
                                               is_package=new.submodule_search_locations is not None)

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        # the import system returns what `sys.modules` holds under the name asked for
        sys.modules[module.__name__] = importlib.import_module(_new_name(module.__name__))

    def get_code(self, name):  # `python -m rag_wright.x`
        new = _new_name(name)
        return importlib.util.find_spec(new).loader.get_code(new)


sys.meta_path.insert(0, _OldName())
warnings.warn("`rag_wright` is now `acumenwright`: import that instead. The old name goes at 1.0.", DeprecationWarning,
              stacklevel=2)
