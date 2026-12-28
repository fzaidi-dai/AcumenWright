# rag-wright is now acumenwright

The engine was renamed. This last version of `rag-wright` holds no code: it installs
[`acumenwright`](https://pypi.org/project/acumenwright/), so upgrading it keeps your product running.

To move over, change the name where you depend on it and keep your extras:

```toml
dependencies = ["acumenwright[apps]>=0.28.0"]  # was "rag-wright[apps]"
```

`import rag_wright` still works, with a deprecation warning, until version 1.0. Change it to `import acumenwright` when it
suits you.
