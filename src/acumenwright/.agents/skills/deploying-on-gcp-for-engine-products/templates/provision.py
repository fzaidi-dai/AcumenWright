"""Run from your laptop: creates and drives ONE deployment of a product on Google Cloud.

Template from the `deploying-on-gcp-for-engine-products` skill (`resources/web-app.md` explains every choice).
Copy it to `deploy/provision.py` beside `machine.py`, `compose.yaml`, `Dockerfile` and `serve.py`. With `machine.py`
it is the only file that names Google.

    gcloud config list                                   # the account you mean (skill, section 2)
    export GCP_PROJECT=... GCP_ZONE=... APP_NAME=yourproduct
    python deploy/provision.py up settings.env           # the service account, the secret, the disk, the machine
    python deploy/provision.py grant                     # only if `up` could not grant: run by an administrator
    python deploy/provision.py deploy                    # send the committed source, build on the machine, start
    python deploy/provision.py tunnel                    # then open http://localhost:8000
    python deploy/provision.py stop | start | status
    python deploy/provision.py destroy                   # asks nothing: deletes the machine, never the data disk

`settings.env` holds the CONTAINER's settings only (the store passwords, the model keys your product calls with),
never your development `.env`. Every name is derived from APP_NAME, so a staging deployment is another APP_NAME.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT = os.environ["GCP_PROJECT"]              # never written here: the tool's stored default must not decide
ZONE = os.environ["GCP_ZONE"]
APP = os.environ.get("APP_NAME", "yourproduct")
MACHINE_TYPE = os.environ.get("MACHINE_TYPE", "e2-standard-4")
DATA_DISK_GB = os.environ.get("DATA_DISK_GB", "50")
BOOT_DISK_GB = os.environ.get("BOOT_DISK_GB", "100")     # the image is built and kept here; a small disk is a slow one
BOOT_DISK_TYPE = os.environ.get("BOOT_DISK_TYPE", "pd-ssd")
BUCKET = os.environ.get("BUCKET", "")            # optional: a bucket this deployment may read and write
PORT = os.environ.get("APP_PORT", "8000")

MACHINE, DISK, SECRET, RULE = f"{APP}-vm", f"{APP}-data", f"{APP}-env", f"{APP}-tunnel-ssh"
ACCOUNT = f"{APP}-run"
ACCOUNT_EMAIL = f"{ACCOUNT}@{PROJECT}.iam.gserviceaccount.com"
LABELS = f"--labels=deployment={APP}"            # one label on everything, to list it and to tear it down
TUNNEL_RANGE = "35.235.240.0/20"                 # the range Google's identity-aware tunnel connects from
ROOT = Path(__file__).resolve().parents[1]


def gcloud(*args: str, stdin: str | None = None, check: bool = True,
           capture: bool = True) -> subprocess.CompletedProcess:
    """The one place the tool is called, so the project is on every call. It goes first: after a `--`, as in
    `compute ssh ... -- -L`, a trailing flag would be handed to ssh."""
    done = subprocess.run(["gcloud", "--project", PROJECT, "--quiet", *args], input=stdin, text=True,
                          capture_output=capture)
    if check and done.returncode != 0:      # the tool's own words, never a bare traceback
        raise SystemExit(f"gcloud {' '.join(args[:4])} failed:\n{(done.stderr or '').strip()}")
    return done


def ensure(what: str, describe: tuple[str, ...], create: tuple[str, ...], stdin: str | None = None) -> None:
    """Create each thing on every run and accept that it is already there."""
    if gcloud(*describe, check=False).returncode == 0:
        print(f"[up] {what}: already there")
        return
    gcloud(*create, stdin=stdin)
    print(f"[up] {what}: created")


def on_machine(command: str) -> None:
    gcloud("compute", "ssh", MACHINE, f"--zone={ZONE}", "--tunnel-through-iap", f"--command={command}",
           capture=False)


def up(settings_file: str) -> None:
    settings = Path(settings_file).read_text(encoding="utf-8")
    ensure("service account", ("iam", "service-accounts", "describe", ACCOUNT_EMAIL),
           ("iam", "service-accounts", "create", ACCOUNT, f"--display-name={APP} runtime"))
    ensure("secret", ("secrets", "describe", SECRET),
           ("secrets", "create", SECRET, "--data-file=-", LABELS), stdin=settings)
    gcloud("secrets", "versions", "add", SECRET, "--data-file=-", stdin=settings)   # the current settings, always
    ensure("data disk", ("compute", "disks", "describe", DISK, f"--zone={ZONE}"),
           ("compute", "disks", "create", DISK, f"--zone={ZONE}", f"--size={DATA_DISK_GB}GB", "--type=pd-balanced",
            LABELS))
    ensure("tunnel rule", ("compute", "firewall-rules", "describe", RULE),
           ("compute", "firewall-rules", "create", RULE, "--direction=INGRESS", "--allow=tcp:22",
            f"--source-ranges={TUNNEL_RANGE}", f"--target-tags={APP}"))
    ensure("machine", ("compute", "instances", "describe", MACHINE, f"--zone={ZONE}"),
           ("compute", "instances", "create", MACHINE, f"--zone={ZONE}", f"--machine-type={MACHINE_TYPE}",
            "--image-family=ubuntu-2404-lts-amd64", "--image-project=ubuntu-os-cloud", f"--boot-disk-size={BOOT_DISK_GB}GB",
            f"--boot-disk-type={BOOT_DISK_TYPE}",
            f"--disk=name={DISK},device-name=data,auto-delete=no",     # deleting the machine keeps the data
            f"--service-account={ACCOUNT_EMAIL}", "--scopes=cloud-platform", f"--tags={APP}", LABELS,
            f"--metadata=app-name={APP},secret-name={SECRET}",
            f"--metadata-from-file=startup-script={Path(__file__).with_name('machine.py')}"))
    try:
        grant()
    except SystemExit as refused:
        raise SystemExit(f"{refused}\n[up] everything is created, but the machine cannot read its settings yet. "
                         "Granting a role needs more than creating things does: ask an administrator of the project "
                         "to run `provision.py grant`, then run `provision.py deploy`.") from None


def grant() -> None:
    """The only step that grants anything. The deployment's account may read ITS secret (not the project's) and use
    ITS bucket. Creating things does not allow granting, so an administrator may have to run this one."""
    member = f"serviceAccount:{ACCOUNT_EMAIL}"
    gcloud("secrets", "add-iam-policy-binding", SECRET, f"--member={member}",
           "--role=roles/secretmanager.secretAccessor")
    if BUCKET:
        gcloud("storage", "buckets", "add-iam-policy-binding", f"gs://{BUCKET}", f"--member={member}",
               "--role=roles/storage.objectUser")
    print("[grant] done")


def deploy() -> None:
    """The committed source as one archive, built on the machine: nothing depends on this laptop's processor."""
    with tempfile.TemporaryDirectory() as folder:
        archive = f"{folder}/src.tar.gz"
        archive_source(archive)
        gcloud("compute", "scp", archive, str(Path(__file__).with_name("machine.py")), f"{MACHINE}:/tmp/",
               f"--zone={ZONE}", "--tunnel-through-iap", capture=False)
    on_machine("sudo python3 /tmp/machine.py deploy /tmp/src.tar.gz")


def archive_source(target: str) -> None:
    subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar.gz", "-o", target, "HEAD"], check=True)


def tunnel() -> None:
    print(f"[tunnel] http://localhost:{PORT} while this runs")
    gcloud("compute", "ssh", MACHINE, f"--zone={ZONE}", "--tunnel-through-iap", "--", "-N", "-L",
           f"{PORT}:localhost:{PORT}", capture=False)


def stop() -> None:
    """Compose first, so each store closes its files in its own time; then the machine."""
    on_machine(f"sudo python3 /opt/{APP}/machine.py stop")
    gcloud("compute", "instances", "stop", MACHINE, f"--zone={ZONE}", capture=False)
    print("[stop] the machine is off; its disks still cost money until they are deleted")


def start() -> None:
    gcloud("compute", "instances", "start", MACHINE, f"--zone={ZONE}", capture=False)


def status() -> None:
    for kind in (("compute", "instances"), ("compute", "disks"), ("secrets",)):
        print(gcloud(*kind, "list", f"--filter=labels.deployment={APP}").stdout.strip() or f"no {kind[-1]}")


def destroy() -> None:
    """Deletes the machine, its rule, its secret and its account. The data disk is left: delete it yourself, on
    purpose, with `gcloud compute disks delete`."""
    gcloud("compute", "instances", "delete", MACHINE, f"--zone={ZONE}", check=False, capture=False)
    gcloud("compute", "firewall-rules", "delete", RULE, check=False, capture=False)
    gcloud("secrets", "delete", SECRET, check=False, capture=False)
    gcloud("iam", "service-accounts", "delete", ACCOUNT_EMAIL, check=False, capture=False)
    print(f"[destroy] kept: the data disk {DISK}")


if __name__ == "__main__":
    actions = {"up": up, "grant": grant, "deploy": deploy, "tunnel": tunnel, "stop": stop, "start": start, "status": status,
               "destroy": destroy}
    if len(sys.argv) < 2 or sys.argv[1] not in actions:
        raise SystemExit(f"usage: provision.py {' | '.join(actions)}")
    actions[sys.argv[1]](*sys.argv[2:])
