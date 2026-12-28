#!/usr/bin/env python3
"""Runs ON the machine, as root, with only the standard library: at every start, at a deploy, and before a stop.

Template from the `deploying-on-gcp-for-engine-products` skill (`resources/web-app.md` explains every choice).
Copy it to `deploy/machine.py`. `provision.py` gives it to the machine as its start-up script and copies it there at
each deploy. This file and `provision.py` are the only ones that name Google: on another host, replace the three
functions marked GOOGLE (where the settings come from, which disk, where the secret is read) and keep the rest.

    machine.py            at start: mount the data disk, install Docker, read the settings, start what is deployed
    machine.py deploy F   unpack the source archive F, build the image, start everything and wait until it answers
    machine.py stop       stop Compose, each store with its own grace period, before the machine goes down
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request

MOUNT = "/mnt/data"
DEVICE = "/dev/disk/by-id/google-data"       # GOOGLE: the stable name of the disk attached as device-name=data
OWNERS = {"arcadedb/databases": 1000, "arcadedb/backups": 1000, "arcadedb/log": 1000,   # the uid each image runs as
          "postgres": 999, "valkey": 999, "models": 10001}


def metadata(path: str) -> str:
    """GOOGLE: a value the platform tells this machine about itself."""
    request = urllib.request.Request(f"http://metadata.google.internal/computeMetadata/v1/{path}",
                                     headers={"Metadata-Flavor": "Google"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.read().decode()


def run(*args: str, env: dict[str, str] | None = None, check: bool = True) -> subprocess.CompletedProcess:
    print("[machine]", *args, flush=True)
    return subprocess.run(args, env=env, check=check)


def mount_data_disk() -> None:
    """Format only a disk with no filesystem; a disk that has one keeps its data."""
    if run("blkid", DEVICE, check=False).returncode != 0:
        run("mkfs.ext4", "-m", "0", DEVICE)
    os.makedirs(MOUNT, exist_ok=True)
    if not os.path.ismount(MOUNT):
        run("mount", "-o", "discard,defaults", DEVICE, MOUNT)
    for folder, uid in OWNERS.items():
        path = os.path.join(MOUNT, folder)
        os.makedirs(path, exist_ok=True)
        os.chown(path, uid, uid)


def install_docker() -> None:
    if shutil.which("docker") is None:
        run("apt-get", "update", "-q")
        run("apt-get", "install", "-y", "-q", "docker.io", "docker-compose-v2", "docker-buildx")


def write_env_file(app: str) -> str:
    """GOOGLE: the settings, read from the secret store as the machine's own service account, into memory-backed
    storage that only root can read. No key file, and nothing written to a disk."""
    project = metadata("project/project-id")
    secret = metadata("instance/attributes/secret-name")
    token = json.loads(metadata("instance/service-accounts/default/token"))["access_token"]
    request = urllib.request.Request(
        f"https://secretmanager.googleapis.com/v1/projects/{project}/secrets/{secret}/versions/latest:access",
        headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(request, timeout=30) as response:
        settings = base64.b64decode(json.loads(response.read())["payload"]["data"])
    os.makedirs(f"/run/{app}", mode=0o700, exist_ok=True)
    path = f"/run/{app}/env"
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as out:
        out.write(settings)
    return path


def compose(app: str, env_file: str, *args: str) -> None:
    env = {**os.environ, "APP_NAME": app, "DATA_DIR": MOUNT, "ENV_FILE": env_file}
    run("docker", "compose", "--env-file", env_file, "-f", f"/opt/{app}/src/deploy/compose.yaml", *args, env=env)


def boot(app: str) -> None:
    mount_data_disk()
    install_docker()
    env_file = write_env_file(app)
    if os.path.exists(f"/opt/{app}/src/deploy/compose.yaml"):
        compose(app, env_file, "up", "-d", "--wait")


def deploy(app: str, archive: str) -> None:
    source_dir = f"/opt/{app}/src"
    shutil.rmtree(source_dir, ignore_errors=True)
    os.makedirs(source_dir)
    with tarfile.open(archive) as source:
        source.extractall(source_dir, filter="data")
    shutil.copy(os.path.abspath(__file__), f"/opt/{app}/machine.py")
    mount_data_disk()
    install_docker()
    env_file = write_env_file(app)
    compose(app, env_file, "build")
    compose(app, env_file, "up", "-d", "--wait")     # returns when every health check passes, or fails


def stop(app: str) -> None:
    """Each service gets its own stop_grace_period to close its files; the machine's own shutdown allows less."""
    compose(app, f"/run/{app}/env", "stop")


if __name__ == "__main__":
    name = metadata("instance/attributes/app-name")
    action = sys.argv[1] if len(sys.argv) > 1 else "boot"
    if action == "boot":
        boot(name)
    elif action == "deploy":
        deploy(name, sys.argv[2])
    elif action == "stop":
        stop(name)
    else:
        raise SystemExit(f"unknown action {action!r}: boot, deploy <archive>, stop")
