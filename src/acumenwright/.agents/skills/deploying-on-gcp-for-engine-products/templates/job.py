"""A job that runs to completion and exits: a list of items, each processed once, its result kept on the data disk
the moment it is done, X/N progress in a log beside it, and one result file at the end. A run that is killed is
resumed by running it again with the same run id: the items already done are skipped.

Template from the `deploying-on-gcp-for-engine-products` skill (`resources/job.md` explains every choice). Copy it to
`deploy/job.py` and name your two functions below (or pass them as settings). It runs in the app's image, as the
`job` service of `compose.yaml`. Host-neutral: nothing here names a cloud.

    docker compose run --rm job <run-id>          # by hand, on any machine
"""
from __future__ import annotations

import importlib
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ITEMS = os.environ.get("JOB_ITEMS", "yourproduct.job:items")       # "module:function" returning the item keys
PROCESS = os.environ.get("JOB_PROCESS", "yourproduct.job:process")  # "module:function": one key -> a JSON-able result
RUNS = os.environ.get("JOB_RUNS_DIR", "/data/jobs")                # <run id>/{items/<key>.json, progress.log, result.json}
WORKERS = int(os.environ.get("JOB_WORKERS", "4"))                  # items in flight at once; bound it to your provider

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,150}")


def _load(target: str):
    module, function = target.split(":")
    return getattr(importlib.import_module(module), function)


def _check_name(name: str) -> str:
    """A run id and an item key become file names: refuse anything that could leave the run's folder."""
    if not _NAME.fullmatch(name):
        raise ValueError(f"{name!r} is not a safe file name (letters, digits, '.', '_' and '-', not starting with one)")
    return name


def _item_path(runs: str, run_id: str, key: str) -> str:
    return os.path.join(runs, _check_name(run_id), "items", f"{_check_name(key)}.json")


def _write_json(path: str, value) -> None:
    """Whole or not at all: a job killed mid-write must not leave half a file that a rerun would read as done."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(f"{path}.tmp", "w", encoding="utf-8") as out:
        json.dump(value, out)
    os.replace(f"{path}.tmp", path)


def run(run_id: str, keys: list[str], process, *, runs: str = RUNS, workers: int = WORKERS) -> dict:
    """Skip the items already on the disk, process the rest, and write `result.json`. Returns the summary."""
    if len(set(keys)) != len(keys):
        raise ValueError("the item keys are not unique: two items would share one result file")
    paths = {key: _item_path(runs, run_id, key) for key in keys}   # refuses an unsafe name before any work
    run_dir = os.path.join(runs, run_id)
    os.makedirs(run_dir, exist_ok=True)
    started = time.monotonic()
    results = {}
    for key, path in paths.items():
        if os.path.exists(path):
            with open(path, encoding="utf-8") as done:
                results[key] = json.load(done)["result"]
    todo = [key for key in keys if key not in results]

    def log(line: str) -> None:
        print(line, flush=True)
        with open(os.path.join(run_dir, "progress.log"), "a", encoding="utf-8") as progress:
            progress.write(f"{time.strftime('%H:%M:%S')} {line}\n")

    log(f"[start] {len(keys)} items: {len(results)} already done, {len(todo)} to run; {workers} at once")
    failed = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(process, key): key for key in todo}
        for i, future in enumerate(as_completed(futures), 1):
            key = futures[future]
            try:
                results[key] = future.result()
                _write_json(paths[key], {"key": key, "result": results[key]})   # kept the moment it is done
                log(f"[job] {i}/{len(todo)} {key} ok")
            except Exception as error:   # noqa: BLE001 -- one item's failure is recorded, the run goes on
                failed[key] = repr(error)
                log(f"[job] {i}/{len(todo)} {key} FAILED {error!r}")
    summary = {"run_id": run_id, "items": len(keys), "done": len(results), "failed": failed,
               "seconds": round(time.monotonic() - started, 1)}
    _write_json(os.path.join(run_dir, "result.json"), {**summary, "results": results})
    log(f"[end] {len(results)}/{len(keys)} done, {len(failed)} failed, {summary['seconds']}s")
    return summary


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: job.py <run-id>")
    outcome = run(sys.argv[1], list(_load(ITEMS)()), _load(PROCESS))
    raise SystemExit(1 if outcome["failed"] else 0)
