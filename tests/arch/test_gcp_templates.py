"""GD-2: the Google Cloud deployment templates keep every rule the skill states, and each guard bites.

The guards parse the files (YAML, the Dockerfile's instructions, an AST), so each rule is planted broken here and seen
to fail: a guard that passes with its rule deleted protects nothing.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_TEMPLATES = (Path(__file__).resolve().parents[2] / "src" / "acumenwright" / ".agents" / "skills"
              / "deploying-on-gcp-for-engine-products" / "templates")
STORES = ("arcadedb", "postgres", "valkey")


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, _TEMPLATES / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


guards = _load("gcp_guards")
CHECKS = {
    "compose.yaml": lambda text: guards.compose_violations(text, stores=STORES),
    "Dockerfile": guards.dockerfile_violations,
    "provision.py": guards.provision_violations,
    "machine.py": guards.machine_violations,
    "job.py": guards.job_violations,
    "model-server.compose.yaml": guards.model_server_violations,
}


def _text(name: str) -> str:
    return (_TEMPLATES / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", CHECKS)
def test_each_template_keeps_every_rule(name):
    assert CHECKS[name](_text(name)) == []


PLANTS = [
    ("a model server anyone can call", "model-server.compose.yaml", "${VLLM_API_KEY:?}", "${VLLM_API_KEY:-}",
     "VLLM_API_KEY must be a required variable"),
    ("the model server's key on its command line", "model-server.compose.yaml", "      - --trust-remote-code\n",
     "      - --trust-remote-code\n      - --api-key=${VLLM_API_KEY}\n", "key on the command line"),
    ("the model server on every interface", "model-server.compose.yaml", '"127.0.0.1:${APP_PORT:-8000}:8000"',
     '"${APP_PORT:-8000}:8000"', "not bound to 127.0.0.1"),
    ("a model server image that moves", "model-server.compose.yaml", "vllm/vllm-openai:v0.34.0", "vllm/vllm-openai:latest",
     "not pinned"),
    ("weights on the boot disk", "model-server.compose.yaml", "${DATA_DIR:?}/models:/models", "/var/models:/models",
     "weights must be a folder under"),
    ("a model server with no GPU", "model-server.compose.yaml", "capabilities: [gpu]", "capabilities: [compute]",
     "no GPU reserved"),
    ("a model server restarted for ever", "model-server.compose.yaml", "restart: on-failure:3", "restart: unless-stopped",
     "restart must be on-failure"),
    ("a model server nobody waits for", "model-server.compose.yaml", '      test: ["CMD", "python3", "-c", ',
     '      note: ["CMD", "python3", "-c", ', "no health check"),
    ("an idle stop that cuts the server off", "machine.py", "    if limit and idle >= limit:\n        stop(app)\n",
     "    if limit and idle >= limit:\n", "idle_check(): stop Compose"),
    ("a store publishes a port", "compose.yaml", "    image: postgres:17.6\n",
     "    image: postgres:17.6\n    ports: [\"5432:5432\"]\n", "a store publishes no port"),
    ("the app on every interface", "compose.yaml", '"127.0.0.1:${APP_PORT:-8000}:8000"', '"${APP_PORT:-8000}:8000"',
     "not bound to 127.0.0.1"),
    ("a store with no health check", "compose.yaml",
     '    healthcheck:\n      test: ["CMD", "valkey-cli", "ping"]\n      interval: 5s\n      timeout: 3s\n'
     "      retries: 30\n", "", "valkey: no health check"),
    ("a store with no stop grace period", "compose.yaml", "      retries: 30\n    stop_grace_period: 60s\n\n  valkey",
     "      retries: 30\n\n  valkey", "postgres: no stop_grace_period"),
    ("a store with no restart policy", "compose.yaml",
     "    image: valkey/valkey:8.1\n    restart: unless-stopped\n", "    image: valkey/valkey:8.1\n",
     "valkey: no restart policy"),
    ("an image not pinned", "compose.yaml", "postgres:17.6", "postgres:latest", "not pinned"),
    ("an image with no tag", "compose.yaml", "valkey/valkey:8.1", "valkey/valkey", "not pinned"),
    ("a store's data off the data disk", "compose.yaml", "${DATA_DIR:?}/postgres:", "/var/lib/pg:",
     "postgres: its data must be a folder under"),
    ("a password written in", "compose.yaml", "POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?}",
     "POSTGRES_PASSWORD: hunter2", "POSTGRES_PASSWORD holds a literal"),
    ("the ArcadeDB password written in", "compose.yaml", "rootPassword=${ARCADEDB_PASSWORD:?}",
     "rootPassword=hunter2", "JAVA_OPTS holds a literal password"),
    ("an unbounded ArcadeDB heap", "compose.yaml",
     "      ARCADEDB_OPTS_MEMORY: ${ARCADEDB_HEAP:--Xms1G -Xmx2G}   # bounded, or the JVM sizes itself to the machine\n",
     "", "no ARCADEDB_OPTS_MEMORY"),
    ("the app with no health check", "compose.yaml", "    healthcheck:   # any answer from the app itself",
     "    labels:   # any answer from the app itself", "app: no health check"),
    ("the app not waiting for a store", "compose.yaml", "      postgres: {condition: service_healthy}\n", "",
     "must depend on postgres"),
    ("the app waiting only for a start", "compose.yaml", "arcadedb: {condition: service_healthy}",
     "arcadedb: {condition: service_started}", "must depend on arcadedb"),
    ("Google named in the Compose file", "compose.yaml", "      HF_HOME: /data/models\n",
     "      HF_HOME: /data/models\n      BUCKET: gs://some-bucket\n", "names something of Google"),
    ("a base image not pinned", "Dockerfile", "python:3.12.8-slim-bookworm", "python:latest", "is not pinned"),
    ("uv not pinned", "Dockerfile", "astral-sh/uv:0.7.9", "astral-sh/uv:latest", "is not pinned"),
    ("a secret built into the image", "Dockerfile", "WORKDIR /app\n", "WORKDIR /app\nENV API_KEY=abc\n",
     "a secret is never built"),
    ("dependencies not from the lock", "Dockerfile", "uv sync --frozen --no-dev --no-install-project",
     "uv sync --no-dev --no-install-project", "every uv sync is --frozen"),
    ("no import check", "Dockerfile", ' && python -c "import yourproduct"', "", "no build-time import check"),
    ("the container as root", "Dockerfile", "USER app\n", "", "must not run as root"),
    ("the project written in", "provision.py", 'os.environ["GCP_PROJECT"]', '"my-project"', "PROJECT must be read"),
    ("the zone with a default", "provision.py", 'os.environ["GCP_ZONE"]', 'os.environ.get("GCP_ZONE", "us-central1-a")',
     "ZONE must be read"),
    ("the project left off a call", "provision.py", '["gcloud", "--project", PROJECT, "--quiet", *args]',
     '["gcloud", "--quiet", *args]', "one gcloud() helper that passes --project"),
    ("gcloud called outside the helper", "provision.py",
     'subprocess.run(["git", "-C", str(ROOT), "archive"', 'subprocess.run(["gcloud", "-C", str(ROOT), "archive"',
     "archive_source: runs gcloud itself"),
    ("the data disk deleted with the machine", "provision.py", "device-name=data,auto-delete=no", "device-name=data",
     "auto-delete=no"),
    ("the data disk created with the machine", "provision.py", 'f"--disk=name={DISK},device-name=data,auto-delete=no"',
     'f"--create-disk=name={DISK}"', "never --create-disk"),
    ("narrow scopes", "provision.py", '"--scopes=cloud-platform", ', "", "--scopes=cloud-platform"),
    ("the default service account", "provision.py", 'f"--service-account={ACCOUNT_EMAIL}", ', "",
     "own service account"),
    ("the Editor role", "provision.py", "roles/storage.objectUser", "roles/editor", "roles/editor is never granted"),
    ("a rule open to everyone", "provision.py", 'TUNNEL_RANGE = "35.235.240.0/20"', 'TUNNEL_RANGE = "0.0.0.0/0"',
     "open to 0.0.0.0/0"),
    ("a secret in the metadata", "provision.py", "app-name={APP},secret-name={SECRET}",
     "app-name={APP},db-password=hunter2", "never put in the machine's metadata"),
    ("a secret's value as an argument", "provision.py", '("secrets", "create", SECRET, "--data-file=-", LABELS)',
     '("secrets", "create", SECRET, f"--data={settings}", LABELS)', "on standard input"),
    ("a delete outside destroy", "provision.py", 'gcloud("compute", "instances", "stop", MACHINE',
     'gcloud("compute", "instances", "delete", MACHINE', "stop: deletes something"),
    ("the disk by its letter", "machine.py", '"/dev/disk/by-id/google-data"', '"/dev/sdb"', "by /dev/disk/by-id/"),
    ("a format on every start", "machine.py",
     '    if run("blkid", DEVICE, check=False).returncode != 0:\n        run("mkfs.ext4", "-m", "0", DEVICE)\n',
     '    run("mkfs.ext4", "-m", "0", DEVICE)\n', "only when blkid finds no filesystem"),
    ("an env file anyone can read", "machine.py", "os.O_TRUNC, 0o600)", "os.O_TRUNC, 0o644)", "0o600"),
    ("a key file on the machine", "machine.py", 'MOUNT = "/mnt/data"', 'MOUNT = "/mnt/data"\nKEY = "/root/key.json"',
     "no key file on the machine"),
    ("no stop before the machine goes down", "machine.py", '    compose(app, f"/run/{app}/env", "stop")\n',
     "    pass\n", "no stop() that stops Compose"),
    ("a job that starts with everything else", "compose.yaml", '    profiles: ["job"]\n', "", "job: needs a profile"),
    ("a job whose run id replaces its program", "compose.yaml", '    entrypoint: ["python", "/app/job.py"]',
     '    command: ["python", "/app/job.py"]', "set `entrypoint`"),
    ("a job that publishes a port", "compose.yaml", '    pull_policy: never\n',
     '    pull_policy: never\n    ports: ["9000:9000"]\n', "a job publishes no port"),
    ("a job tied to its session", "machine.py", 'run("systemd-run", f"--unit={app}-job-{run_id}", "--collect", ',
     'run(', "start the run detached"),
    ("a result written in place", "job.py", '    os.replace(f"{path}.tmp", path)\n', "", "os.replace"),
    ("an unchecked file name", "job.py",
     'os.path.join(runs, _check_name(run_id), "items", f"{_check_name(key)}.json")',
     'os.path.join(runs, run_id, "items", f"{key}.json")', "through _check_name"),
    ("a rerun that redoes everything", "job.py", "        if os.path.exists(path):\n", "        if True:\n",
     "skip the items whose result is already"),
    ("no result file", "job.py", 'os.path.join(run_dir, "result.json")', 'os.path.join(run_dir, "out.json")',
     "write result.json at the end"),
    ("progress not flushed", "job.py", "        print(line, flush=True)\n", "        print(line)\n", "X/N progress"),
    ("Google named in the job", "job.py", 'RUNS = os.environ.get("JOB_RUNS_DIR", "/data/jobs")',
     'RUNS = os.environ.get("JOB_RUNS_DIR", "gs://bucket/jobs")', "names something of Google"),
]


@pytest.mark.parametrize(("what", "name", "old", "new", "expected"), PLANTS, ids=[p[0] for p in PLANTS])
def test_each_rule_bites_when_planted_broken(what, name, old, new, expected):
    text = _text(name)
    assert text.count(old) == 1, f"the plant for {what!r} must match exactly once"
    new_text = text.replace(old, new)
    violations = CHECKS[name](new_text)
    assert any(expected in v for v in violations), violations


def test_with_managed_databases_the_compose_file_keeps_every_other_rule():
    import yaml

    document = yaml.safe_load(_text("compose.yaml"))
    for store in STORES:
        del document["services"][store]
    del document["services"]["app"]["depends_on"]
    assert guards.compose_violations(yaml.safe_dump(document), stores=()) == []


def test_a_rule_kept_only_in_a_comment_does_not_pass():
    text = _text("provision.py").replace("device-name=data,auto-delete=no", "device-name=data")
    text += "\n# --disk=name=x,auto-delete=no\n"
    assert any("auto-delete=no" in v for v in guards.provision_violations(text))


def test_the_front_end_answers_deep_links_with_its_index_and_serves_only_its_own_files(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    serve = _load("serve")
    site = tmp_path / "site"
    (site / "assets").mkdir(parents=True)
    (site / "index.html").write_text("<title>the product</title>", encoding="utf-8")
    (site / "assets" / "app.js").write_text("js", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("not served", encoding="utf-8")
    web_app = FastAPI()

    @web_app.get("/api/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    serve.serve_frontend(web_app, str(site))
    client = TestClient(web_app)
    assert client.get("/api/health").json() == {"ok": True}
    assert client.get("/assets/app.js").text == "js"
    assert "the product" in client.get("/cases/123").text
    assert "not served" not in client.get("/../secret.txt").text
    assert "not served" not in client.get("/%2e%2e/secret.txt").text


job = _load("job")


def test_a_run_keeps_each_finished_item_and_a_rerun_does_only_what_is_left(tmp_path):
    seen: list[str] = []
    attempts: list[str] = []

    def flaky(key: str) -> dict:
        seen.append(key)
        attempts.append(key)
        if key == "b" and attempts.count("b") == 1:
            raise RuntimeError("the provider timed out")
        return {"length": len(key)}

    first = job.run("r1", ["a", "b", "c"], flaky, runs=str(tmp_path), workers=2)
    assert first["done"] == 2 and list(first["failed"]) == ["b"]
    assert sorted(p.name for p in (tmp_path / "r1" / "items").iterdir()) == ["a.json", "c.json"]

    seen.clear()
    second = job.run("r1", ["a", "b", "c"], flaky, runs=str(tmp_path), workers=2)
    assert seen == ["b"], "a rerun does only the item that failed"
    assert second["done"] == 3 and second["failed"] == {}
    progress = (tmp_path / "r1" / "progress.log").read_text(encoding="utf-8")
    assert "[start] 3 items: 2 already done, 1 to run" in progress and "[job] 1/1 b ok" in progress
    assert not list(tmp_path.rglob("*.tmp"))


@pytest.mark.parametrize("keys", [["../escape"], ["a/b"], [".hidden"], ["same", "same"], [""]])
def test_a_key_that_is_not_a_safe_unique_file_name_is_refused(tmp_path, keys):
    with pytest.raises(ValueError):
        job.run("r1", keys, lambda key: key, runs=str(tmp_path))
    assert not (tmp_path / "r1" / "items").exists()


def test_an_unsafe_run_id_is_refused_before_any_work(tmp_path):
    with pytest.raises(ValueError):
        job.run("../r1", ["a"], lambda key: key, runs=str(tmp_path))
