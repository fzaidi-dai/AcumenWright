#!/usr/bin/env python3
"""Runs ON the machine, as root, with only the standard library: at every start, at a deploy, and before a stop.

Template from the `deploying-on-gcp-for-engine-products` skill (`resources/web-app.md` explains every choice).
Copy it to `deploy/machine.py`. `provision.py` gives it to the machine as its start-up script and copies it there at
each deploy. This file and `provision.py` are the only ones that name Google: on another host, replace the three
functions marked GOOGLE (where the settings come from, which disk, where the secret is read) and keep the rest.

    machine.py            at start: mount the data disk, install Docker, read the settings, start what is deployed
    machine.py deploy F   unpack the source archive F, build the image, start everything and wait until it answers
    machine.py stop       stop Compose, each store with its own grace period, before the machine goes down
    machine.py idle-check turn the machine off if nothing was asked of it for the deployment's idle limit
    machine.py job R      start run R of the job, detached from this session (add --then-stop to power off after it)
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request

MOUNT = "/mnt/data"
DEVICE = "/dev/disk/by-id/google-data"       # GOOGLE: the stable name of the disk attached as device-name=data
TOOLKIT_KEY = "/etc/apt/keyrings/nvidia-container-toolkit.asc"
OWNERS = {"arcadedb/databases": 1000, "arcadedb/backups": 1000, "arcadedb/log": 1000,   # the uid each image runs as
          "postgres": 999, "valkey": 999, "models": 10001, "jobs": 10001}


def metadata(path: str) -> str:
    """GOOGLE: a value the platform tells this machine about itself."""
    request = urllib.request.Request(f"http://metadata.google.internal/computeMetadata/v1/{path}",
                                     headers={"Metadata-Flavor": "Google"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.read().decode()


def attribute(name: str) -> str:
    """GOOGLE: a setting `provision.py` gave this machine, or nothing."""
    try:
        return metadata(f"instance/attributes/{name}")
    except urllib.error.HTTPError:
        return ""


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
    run("resize2fs", DEVICE)                     # takes up a disk that was grown; does nothing otherwise
    for folder, uid in OWNERS.items():
        path = os.path.join(MOUNT, folder)
        os.makedirs(path, exist_ok=True)
        os.chown(path, uid, uid)


def install_docker() -> None:
    if shutil.which("docker") is None:
        run("apt-get", "update", "-q")
        run("apt-get", "install", "-y", "-q", "docker.io", "docker-compose-v2", "docker-buildx")


def install_gpu() -> None:
    """Only on a machine created with an accelerator: its driver, then the toolkit that lets a container use it."""
    if not attribute("gpu"):
        return
    if shutil.which("nvidia-smi") is None:
        run("apt-get", "install", "-y", "-q", "ubuntu-drivers-common")
        run("ubuntu-drivers", "install", "--gpgpu")      # the driver already built for this kernel: nothing compiles
        installed = subprocess.run(["dpkg-query", "-W", "-f", "${Package}\n"], capture_output=True, text=True,
                                   check=True).stdout
        version = re.search(r"libnvidia-compute-(\d+)-server", installed).group(1)
        run("apt-get", "install", "-y", "-q", f"nvidia-utils-{version}-server")    # nvidia-smi, at the same version
    run("modprobe", "nvidia")                    # installing does not load it
    if shutil.which("nvidia-ctk") is None:
        os.makedirs("/etc/apt/keyrings", exist_ok=True)
        urllib.request.urlretrieve("https://nvidia.github.io/libnvidia-container/gpgkey", TOOLKIT_KEY)
        with open("/etc/apt/sources.list.d/nvidia-container-toolkit.list", "w", encoding="utf-8") as sources:
            sources.write(f"deb [signed-by={TOOLKIT_KEY}] "
                          "https://nvidia.github.io/libnvidia-container/stable/deb/$(ARCH) /\n")
        run("apt-get", "update", "-q")
        run("apt-get", "install", "-y", "-q", "nvidia-container-toolkit")
        run("nvidia-ctk", "runtime", "configure", "--runtime=docker")
        run("systemctl", "restart", "docker")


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


def compose_files(app: str) -> list[str]:
    """The files `provision.py` named, in order: a later one adds to an earlier one (the accelerator, for one)."""
    names = (attribute("compose-files") or "deploy/compose.yaml").split(":")
    return [part for name in names for part in ("-f", f"/opt/{app}/src/{name}")]


def compose(app: str, env_file: str, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    env = {**os.environ, "APP_NAME": app, "DATA_DIR": MOUNT, "ENV_FILE": env_file}
    return run("docker", "compose", "--env-file", env_file, *compose_files(app), *args, env=env, check=check)


def boot(app: str) -> None:
    mount_data_disk()
    install_docker()
    install_gpu()
    env_file = write_env_file(app)
    if os.path.exists(f"/opt/{app}/src"):
        watch_idle(app)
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
    install_gpu()
    env_file = write_env_file(app)
    watch_idle(app)
    compose(app, env_file, "build")
    compose(app, env_file, "up", "-d", "--wait")     # returns when every health check passes, or fails
    run("docker", "image", "prune", "-f")            # the image this deploy replaced; each one left fills the disk


def stop(app: str) -> None:
    """Each service gets its own stop_grace_period to close its files; the machine's own shutdown allows less."""
    compose(app, f"/run/{app}/env", "stop")


def watch_idle(app: str) -> None:
    """Every minute from now until the machine stops: `idle_check`. Only for a deployment that set an idle limit."""
    if attribute("idle-stop-minutes"):
        run("systemd-run", f"--unit={app}-idle", "--collect", "--on-active=60", "--on-unit-active=60",
            sys.executable, f"/opt/{app}/machine.py", "idle-check", check=False)     # already watching: refused


def activity(app: str) -> str:
    """What has been asked of the server so far, as text that changes whenever anything is asked or is running."""
    try:
        with urllib.request.urlopen(attribute("idle-metrics-url"), timeout=10) as response:
            lines = [line for line in response.read().decode().splitlines() if not line.startswith("#")]
    except OSError:
        up = subprocess.run(["docker", "compose", *compose_files(app), "ps", "-q", "--status", "running"],
                            capture_output=True, text=True, env={**os.environ, "APP_NAME": app}).stdout.strip()
        return f"starting {time.time()}" if up else "down"      # still loading is work; a server that ended is not
    if any(float(line.split()[-1]) > 0 for line in lines if "requests_running" in line or "requests_waiting" in line):
        return f"busy {time.time()}"
    return " ".join(line for line in lines if "request_success_total" in line)


def idle_check(app: str) -> None:
    """Turn the machine off once nothing has been asked of it for the limit. A GPU left on is the main waste here."""
    limit = float(attribute("idle-stop-minutes") or 0) * 60
    state, now, seen = f"/run/{app}/idle", time.time(), activity(app)
    previous = json.load(open(state, encoding="utf-8")) if os.path.exists(state) else {}
    if seen != previous.get("seen"):
        os.makedirs(f"/run/{app}", mode=0o700, exist_ok=True)
        with open(state, "w", encoding="utf-8") as out:
            json.dump({"seen": seen, "since": now}, out)
        return
    idle = now - previous["since"]
    print(f"[machine] idle for {idle:.0f} s of {limit:.0f}", flush=True)
    if limit and idle >= limit:
        stop(app)
        run("systemctl", "poweroff")


def job(app: str, run_id: str, *flags: str) -> None:
    """Start the run as a unit of its own, so it outlives the session that asked for it."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,150}", run_id):
        raise SystemExit(f"{run_id!r} is not a safe run id")
    run("systemd-run", f"--unit={app}-job-{run_id}", "--collect", sys.executable, os.path.abspath(__file__),
        "job-run", run_id, *flags)


def job_run(app: str, run_id: str, *flags: str) -> None:
    """The run itself: the job in its container, its result copied off the machine, then the machine off if asked."""
    done = compose(app, f"/run/{app}/env", "run", "--rm", "job", run_id, check=False)
    upload_result(run_id)
    if "--then-stop" in flags:
        stop(app)
        run("systemctl", "poweroff")     # a machine that shuts itself down stops costing for its processor
    raise SystemExit(done.returncode)


def upload_result(run_id: str) -> None:
    """GOOGLE: copy the run's result and progress log to the deployment's bucket, if it has one."""
    bucket = attribute("bucket")
    if not bucket:
        print("[machine] no bucket set: the result stays on the data disk", flush=True)
        return
    token = json.loads(metadata("instance/service-accounts/default/token"))["access_token"]
    for name in ("result.json", "progress.log"):
        path = f"{MOUNT}/jobs/{run_id}/{name}"
        if not os.path.exists(path):
            continue
        with open(path, "rb") as source:
            request = urllib.request.Request(
                f"https://storage.googleapis.com/upload/storage/v1/b/{bucket}/o?uploadType=media"
                f"&name=jobs/{run_id}/{name}", data=source.read(), method="POST",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/octet-stream"})
        with urllib.request.urlopen(request, timeout=120):
            print(f"[machine] copied {name} to the bucket", flush=True)


if __name__ == "__main__":
    name = metadata("instance/attributes/app-name")
    action = sys.argv[1] if len(sys.argv) > 1 else "boot"
    if action == "boot":
        boot(name)
    elif action == "deploy":
        deploy(name, sys.argv[2])
    elif action == "stop":
        stop(name)
    elif action == "idle-check":
        idle_check(name)
    elif action == "job":
        job(name, *sys.argv[2:])
    elif action == "job-run":
        job_run(name, *sys.argv[2:])
    else:
        raise SystemExit(f"unknown action {action!r}: boot, deploy <archive>, stop, job <run-id>")
