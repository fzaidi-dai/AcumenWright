"""Guards for a product's Google Cloud deployment files: each rule the skill states, checked by PARSING the file.

Copy this beside your tests and assert each function returns `[]` on your copies:

    compose_violations(Path("deploy/compose.yaml").read_text(), stores=("arcadedb", "postgres", "valkey"))
    dockerfile_violations(Path("deploy/Dockerfile").read_text())
    provision_violations(Path("deploy/provision.py").read_text())
    machine_violations(Path("deploy/machine.py").read_text())
    job_violations(Path("deploy/job.py").read_text())
    model_server_violations(Path("deploy/model-server.compose.yaml").read_text())

The Compose file is read as YAML, the scripts as an AST, the Dockerfile as its instructions. Nothing searches text, so
a rule kept only in a comment or a docstring does not pass. Break each rule once and watch its guard fail.
"""
from __future__ import annotations

import ast
import re

import yaml

_SECRET_NAME = re.compile(r"PASSWORD|SECRET|TOKEN|API_KEY|PRIVATE_KEY", re.I)
_REFERENCE = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*(:?[?-][^}]*)?\}")
_GOOGLE = re.compile(r"gcloud|googleapis|gs://|metadata\.google", re.I)
_BROAD_ROLES = {"roles/editor", "roles/owner"}


# --- the Compose file ------------------------------------------------------------------------------------------------
def _environment(service: dict) -> dict[str, str]:
    env = service.get("environment") or {}
    if isinstance(env, list):
        env = dict(item.split("=", 1) if "=" in item else (item, "") for item in env)
    return {str(k): "" if v is None else str(v) for k, v in env.items()}


def _pinned(image: str) -> bool:
    tag = image.rsplit(":", 1)[1] if ":" in image.rsplit("/", 1)[-1] else ""
    return bool(tag) and tag != "latest"


def compose_violations(text: str, *, stores: tuple[str, ...], app: str = "app") -> list[str]:
    """The rules for `compose.yaml`. `stores` names the store services your file keeps (`()` with managed databases)."""
    found: list[str] = []
    services = (yaml.safe_load(text) or {}).get("services") or {}
    if _GOOGLE.search(yaml.safe_dump(services)):
        found.append("the Compose file names something of Google's; keep it host-neutral")
    for name in (app, *stores):
        if name not in services:
            found.append(f"no service named {name}")
    for name, service in services.items():
        for key, value in _environment(service).items():
            literal = _REFERENCE.sub("", value).strip()
            if _SECRET_NAME.search(key) and literal:
                found.append(f"{name}: {key} holds a literal; reference a variable from the env file")
            if key == "JAVA_OPTS" and re.search(r"[Pp]assword=\S", literal):
                found.append(f"{name}: JAVA_OPTS holds a literal password")
        if "image" in service and not _pinned(str(service["image"])):
            found.append(f"{name}: image {service['image']} is not pinned to a version")
    for name in stores:
        service = services.get(name) or {}
        if service.get("ports"):
            found.append(f"{name}: a store publishes no port")
        if not (service.get("healthcheck") or {}).get("test"):
            found.append(f"{name}: no health check, so the app cannot wait for it to answer")
        if "stop_grace_period" not in service:
            found.append(f"{name}: no stop_grace_period, so a stop can cut it off mid-write")
        if "restart" not in service:
            found.append(f"{name}: no restart policy")
        mounts = [str(v if isinstance(v, str) else v.get("source", "")) for v in service.get("volumes") or []]
        if not mounts or not all(m.startswith("${DATA_DIR") for m in mounts):
            found.append(f"{name}: its data must be a folder under ${{DATA_DIR}}, the data disk")
    job = services.get("job")
    if job is not None:
        if not job.get("profiles"):
            found.append("job: needs a profile, or `up` starts a run every time the machine starts")
        if not job.get("entrypoint"):
            found.append("job: set `entrypoint`; `run job <run-id>` replaces `command` with the run id")
        if job.get("ports"):
            found.append("job: a job publishes no port")
    if "arcadedb" in stores and "ARCADEDB_OPTS_MEMORY" not in _environment(services.get("arcadedb") or {}):
        found.append("arcadedb: no ARCADEDB_OPTS_MEMORY, so the JVM sizes its heap to the whole machine")
    web = services.get(app) or {}
    if not (web.get("healthcheck") or {}).get("test"):
        found.append(f"{app}: no health check, so a deploy returns before the app answers")
    for port in web.get("ports") or []:
        published = port if isinstance(port, str) else f"{port.get('host_ip', '')}:{port.get('published', '')}"
        if not published.startswith("127.0.0.1:"):
            found.append(f"{app}: port {published} is not bound to 127.0.0.1")
    depends = web.get("depends_on") or {}
    for name in stores:
        condition = depends.get(name, {}).get("condition") if isinstance(depends, dict) else None
        if condition != "service_healthy":
            found.append(f"{app}: must depend on {name} with condition service_healthy")
    return found


# --- the Dockerfile --------------------------------------------------------------------------------------------------
def _instructions(text: str) -> list[tuple[str, str]]:
    joined = re.sub(r"\\\s*\n", " ", text)
    lines = (line.strip() for line in joined.splitlines())
    return [(line.split(None, 1)[0].upper(), line.split(None, 1)[1] if " " in line else "")
            for line in lines if line and not line.startswith("#")]


def dockerfile_violations(text: str) -> list[str]:
    found: list[str] = []
    steps = _instructions(text)
    stages = {rest.split()[-1] for op, rest in steps if op == "FROM" and " AS " in rest.upper()}
    for op, rest in steps:
        if op == "FROM" and rest.split()[0] not in stages and not _pinned(rest.split()[0]):
            found.append(f"base image {rest.split()[0]} is not pinned to a version")
        if op in ("ENV", "ARG") and _SECRET_NAME.search(rest.split("=")[0]):
            found.append(f"{op} {rest.split('=')[0].strip()}: a secret is never built into an image")
        if op == "COPY" and rest.startswith("--from=") and not _pinned(rest.split()[0].split("=", 1)[1]) \
                and rest.split()[0].split("=", 1)[1] not in stages:
            found.append(f"COPY {rest.split()[0]} is not pinned to a version")
    runs = [rest for op, rest in steps if op == "RUN"]
    syncs = [run for run in runs if "uv sync" in run]
    if not syncs or not all("--frozen" in run for run in syncs):
        found.append("dependencies must install from the lock: every uv sync is --frozen")
    if not any(re.search(r"python -c .*import", run) for run in runs):
        found.append("no build-time import check, so a broken image is found only when a container starts")
    users = [rest for op, rest in steps if op == "USER"]
    if not users or users[-1].split(":")[0] in ("root", "0"):
        found.append("the container must not run as root: end with a USER that is not root")
    return found


# --- the scripts -----------------------------------------------------------------------------------------------------
def _strings(node: ast.AST) -> list[str]:
    """Every string under a node, docstrings left out. An f-string is one string, each `{value}` kept as `{}`, so
    `f"--disk=name={DISK},auto-delete=no"` is read whole."""
    doc = {id(n.body[0].value) for n in ast.walk(node)
           if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
           and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    found: list[str] = []

    def visit(n: ast.AST) -> None:
        if isinstance(n, ast.JoinedStr):
            found.append("".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values))
            return
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc:
            found.append(n.value)
        for child in ast.iter_child_nodes(n):
            visit(child)

    visit(node)
    return found


def _functions(tree: ast.Module) -> dict[str, ast.FunctionDef]:
    return {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}


def _env_only(tree: ast.Module, names: tuple[str, ...]) -> list[str]:
    """Each named module constant must be read with `os.environ[...]`: no default, no literal."""
    found = []
    for name in names:
        values = [n.value for n in tree.body if isinstance(n, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)]
        ok = values and all(isinstance(v, ast.Subscript) and ast.unparse(v.value) == "os.environ" for v in values)
        if not ok:
            found.append(f"{name} must be read with os.environ[...], with no default written in the script")
    return found


def _commands(node: ast.AST) -> list[tuple[list[str], list[str]]]:
    """Each gcloud command under a node, as (its leading words, every string in it): a `gcloud(...)` call, or a
    tuple of arguments handed to a helper that calls it."""
    found = []
    for n in ast.walk(node):
        parts = n.args if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "gcloud" \
            else n.elts if isinstance(n, ast.Tuple) else None
        if not parts or not isinstance(parts[0], ast.Constant):
            continue
        words = []
        for part in parts:
            if not (isinstance(part, ast.Constant) and isinstance(part.value, str)) or part.value.startswith("-"):
                break
            words.append(part.value)
        found.append((words, [s for part in parts for s in _strings(part)]))
    return found


def provision_violations(source: str) -> list[str]:
    """The rules for `provision.py`, the only file run from a laptop that names Google."""
    found: list[str] = []
    tree = ast.parse(source)
    functions = _functions(tree)
    found += _env_only(tree, ("PROJECT", "ZONE"))
    helper = functions.get("gcloud")
    if helper is None or "--project" not in _strings(helper):
        found.append("every gcloud call goes through one gcloud() helper that passes --project")
    for name, function in functions.items():
        if name != "gcloud" and "gcloud" in _strings(function):
            found.append(f"{name}: runs gcloud itself; only gcloud() may, so --project is never left out")
    for text in _strings(tree):
        if text in _BROAD_ROLES or text.removeprefix("--role=") in _BROAD_ROLES:
            found.append(f"{text} is never granted; give only the roles the deployment needs")
        if "0.0.0.0/0" in text:
            found.append("no firewall rule is open to 0.0.0.0/0")
    if any(t.startswith("--metadata=") and _SECRET_NAME.search(t.replace("secret-name", ""))
           for t in _strings(tree)):
        found.append("a secret is never put in the machine's metadata")
    commands = _commands(tree)
    created = [flags for words, flags in commands if words[:3] == ["compute", "instances", "create"]]
    flags = [f for each in created for f in each]
    if not created:
        found.append("no gcloud compute instances create command found")
    else:
        if not any(f.startswith("--disk=") and "auto-delete=no" in f for f in flags):
            found.append("the data disk must be attached with --disk=...,auto-delete=no")
        if any(f.startswith("--create-disk") for f in flags):
            found.append("create the data disk on its own, then attach it; never --create-disk")
        if "--scopes=cloud-platform" not in flags:
            found.append("the machine needs --scopes=cloud-platform, with the roles doing the restricting")
        if not any(f.startswith("--service-account") for f in flags):
            found.append("the machine must run as the deployment's own service account")
    for name, function in functions.items():
        if name != "destroy" and any("delete" in words for words, _ in _commands(function)):
            found.append(f"{name}: deletes something; deleting belongs only in destroy()")
    for words, strings in commands:
        if words[:2] == ["secrets", "create"] or words[:3] == ["secrets", "versions", "add"]:
            if "--data-file=-" not in strings:
                found.append("a secret's value goes to gcloud on standard input (--data-file=-), never as an argument")
    return found


def machine_violations(source: str) -> list[str]:
    """The rules for `machine.py`, which runs on the machine at every start."""
    found: list[str] = []
    tree = ast.parse(source)
    functions = _functions(tree)
    mount = functions.get("mount_data_disk")
    if mount is None:
        found.append("no mount_data_disk()")
    else:
        text = _strings(mount)
        if not any("/dev/disk/by-id/" in s for s in _strings(tree)):
            found.append("mount the data disk by /dev/disk/by-id/..., never by a letter")
        if any(re.fullmatch(r"/dev/sd[a-z]\d*", s) for s in _strings(tree)):
            found.append("a disk named by its letter moves between starts")
        formats = [n for n in ast.walk(mount) if isinstance(n, ast.Call) and any(
            isinstance(a, ast.Constant) and str(a.value).startswith("mkfs") for a in ast.walk(n))]
        guarded = any(isinstance(n, ast.If) and any(f in ast.walk(n) for f in formats) for n in ast.walk(mount))
        if not formats or not guarded or "blkid" not in " ".join(text):
            found.append("format the data disk only when blkid finds no filesystem on it")
    secrets = functions.get("write_env_file")
    if secrets is None:
        found.append("no write_env_file()")
    else:
        opens = [n for n in ast.walk(secrets) if isinstance(n, ast.Call) and ast.unparse(n.func) == "os.open"]
        if not opens or not all(isinstance(n.args[-1], ast.Constant) and n.args[-1].value == 0o600 for n in opens):
            found.append("the env file must be created with os.open(..., 0o600), readable by root only")
    for text in _strings(tree):
        if re.search(r"\.json$", text) and "key" in text.lower():
            found.append("no key file on the machine: use the attached service account")
    launch = functions.get("job")
    if launch is not None and "systemd-run" not in _strings(launch):
        found.append("job(): start the run detached (systemd-run), or it dies with the session that started it")
    idle = functions.get("idle_check")
    if idle is not None:
        calls = [ast.unparse(n.func) for n in ast.walk(idle) if isinstance(n, ast.Call)]
        if "stop" not in calls or not any("poweroff" in s for s in _strings(idle)):
            found.append("idle_check(): stop Compose, then power the machine off")
    stop = functions.get("stop")
    if stop is None or not any("stop" in s for s in _strings(stop)):
        found.append("no stop() that stops Compose before the machine goes down")
    return found


def job_violations(source: str) -> list[str]:
    """The rules for `job.py`, which runs in the app's image."""
    found: list[str] = []
    tree = ast.parse(source)
    functions = _functions(tree)

    def calls(name: str) -> list[str]:
        return [ast.unparse(n.func) for n in ast.walk(functions[name]) if isinstance(n, ast.Call)] \
            if name in functions else []

    if _GOOGLE.search(" ".join(_strings(tree))):
        found.append("job.py names something of Google's; keep it host-neutral")
    if "os.replace" not in calls("_write_json"):
        found.append("_write_json must write a temporary file and os.replace it, so a file is whole or absent")
    if "_check_name" not in calls("_item_path"):
        found.append("_item_path must pass the run id and the key through _check_name")
    if "os.path.exists" not in calls("run"):
        found.append("run() must skip the items whose result is already on the disk")
    if "_write_json" not in calls("run") or "result.json" not in _strings(functions.get("run", tree)):
        found.append("run() must keep each item as it finishes and write result.json at the end")
    flushed = [n for n in ast.walk(functions.get("run", tree)) if isinstance(n, ast.Call)
               and any(k.arg == "flush" and isinstance(k.value, ast.Constant) and k.value.value is True
                       for k in n.keywords)]
    if not flushed or not any("/{}" in s or "{}/{}" in s for s in _strings(functions.get("run", tree))):
        found.append("run() must print X/N progress, flushed, as each item finishes")
    return found


# --- the model server's Compose file ---------------------------------------------------------------------------------
def model_server_violations(text: str, *, service: str = "vllm") -> list[str]:
    """The rules for `model-server.compose.yaml`."""
    server = ((yaml.safe_load(text) or {}).get("services") or {}).get(service)
    if server is None:
        return [f"no service named {service}"]
    found: list[str] = []
    if not _pinned(str(server.get("image", ""))):
        found.append(f"image {server.get('image')} is not pinned to a version")
    key = _environment(server).get("VLLM_API_KEY", "")
    if not re.fullmatch(r"\$\{[A-Za-z_][A-Za-z0-9_]*:\?[^}]*\}", key):
        found.append("VLLM_API_KEY must be a required variable from the env file: without a key the server answers anyone")
    if any("api-key" in str(part) for part in server.get("command") or []):
        found.append("the key on the command line shows in the process list; vLLM reads VLLM_API_KEY itself")
    if not all(str(port).startswith("127.0.0.1:") for port in server.get("ports") or []):
        found.append("the server's port is not bound to 127.0.0.1; reach it through the tunnel")
    mounts = [str(v if isinstance(v, str) else v.get("source", "")) for v in server.get("volumes") or []]
    if not mounts or not all(m.startswith("${DATA_DIR") for m in mounts):
        found.append("the weights must be a folder under ${DATA_DIR}, the data disk, or every new machine downloads them")
    devices = ((server.get("deploy") or {}).get("resources") or {}).get("reservations", {}).get("devices") or []
    if not any("gpu" in (device.get("capabilities") or []) for device in devices):
        found.append("no GPU reserved for the server")
    if not (server.get("healthcheck") or {}).get("test"):
        found.append("no health check, so a deploy cannot wait for the model to load")
    if not str(server.get("restart", "")).startswith("on-failure"):
        found.append("restart must be on-failure:N: a server restarted for ever keeps the idle stop from turning the machine off")
    return found
