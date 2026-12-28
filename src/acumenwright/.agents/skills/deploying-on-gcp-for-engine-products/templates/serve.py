"""What the container runs: your FastAPI app, with the built front end served after its own routes.

Template from the `deploying-on-gcp-for-engine-products` skill. Copy it to `deploy/serve.py` and set `APP_FACTORY`
(or pass it as a setting). Host-neutral: nothing here names a cloud.
"""
from __future__ import annotations

import importlib
import os

APP_FACTORY = os.environ.get("APP_FACTORY", "yourproduct.api:create_app")   # "module:function" returning the app
FRONTEND_DIR = os.environ.get("FRONTEND_DIR", "/app/frontend")


def serve_frontend(web_app, directory: str) -> None:
    """The built front end, after the app's own routes so the API wins. A path that is not a file gets `index.html`,
    so a deep link the front end routes itself (`/cases/123`) loads instead of answering 404."""
    from fastapi.responses import FileResponse

    root = os.path.realpath(directory)

    @web_app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> FileResponse:
        target = os.path.realpath(os.path.join(root, path))
        if target.startswith(root + os.sep) and os.path.isfile(target):
            return FileResponse(target)
        return FileResponse(os.path.join(root, "index.html"))


def build():
    module, factory = APP_FACTORY.split(":")
    web_app = getattr(importlib.import_module(module), factory)()
    if os.path.isdir(FRONTEND_DIR):
        serve_frontend(web_app, FRONTEND_DIR)
    return web_app


def __getattr__(name: str):
    """`uvicorn serve:app` builds the app on first use, so importing this file starts nothing."""
    if name == "app":
        globals()["app"] = build()
        return globals()["app"]
    raise AttributeError(name)
