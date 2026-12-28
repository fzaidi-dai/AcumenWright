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
}


def _text(name: str) -> str:
    return (_TEMPLATES / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", CHECKS)
def test_each_template_keeps_every_rule(name):
    assert CHECKS[name](_text(name)) == []


PLANTS = [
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
