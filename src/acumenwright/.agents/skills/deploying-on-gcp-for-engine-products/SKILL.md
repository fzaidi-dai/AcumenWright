---
name: deploying-on-gcp-for-engine-products
description: Deploy what a product on the AcumenWright engine runs on Google Cloud, on a virtual machine running Docker Compose - a web app with its stores (ArcadeDB, PostgreSQL, Valkey), a job that runs to completion and exits (an ingest, an eval, a backfill), or a model server (an LLM on vLLM, on a GPU). The Compose file is kept apart from everything specific to Google, so the same file runs on another cloud's machine or a customer's own server. The rules all three share - which project and account a command reaches, a data disk that outlives its machine, secrets from Secret Manager, a service account with only the roles it needs, no store port open to the Internet, building on the machine, starting and stopping, cost, and guards that parse the files. Load before writing or changing any Google Cloud deploy script or Compose file for a product, or when a command reaches the wrong project, a machine cannot read its secret, data is gone after a machine was deleted, or a stopped machine still costs money.
---

# Deploying on Google Cloud

Three shapes on one kind of host: **a virtual machine running Docker Compose**. Not Cloud Run: a product's stores need
a disk and a private network, and one Compose file that holds the app and its stores also runs on any other cloud's
machine or on a customer's own server.

**Where each rule comes from.** Rules marked **(measured)** come from our own deployments on Google Cloud: a bulk
ingest, and a minimal product with three stores (figures in [resources/web-app.md](resources/web-app.md)). Rules
marked **(any host)** are about containers and are told in full in
[the Modal skill](../deploying-on-modal-for-engine-products/SKILL.md), sections 3 and 7; read them there.

## 0. Pick the shape

| Shape | What runs on the machine | GPU | How it stops | Its recipe |
|---|---|---|---|---|
| **web app with its stores** | Compose: the app (backend and built front end) and each store as its own service | none | it stays up; you stop the machine when nobody needs it | [resources/web-app.md](resources/web-app.md), templates [Dockerfile](templates/Dockerfile), [compose.yaml](templates/compose.yaml), [serve.py](templates/serve.py), [machine.py](templates/machine.py), [provision.py](templates/provision.py) |
| **job** | the same image, run once with `docker compose run`, writing its progress and its result | your choice | it exits; the machine can then stop itself | [resources/job.md](resources/job.md), template [job.py](templates/job.py) |
| **model server** | vLLM in a container | L4 for a 4-8B model, A100 for a 27B | it stops its own machine after a set idle time | [resources/model-server.md](resources/model-server.md), [`templates/model-server.compose.yaml`](templates/model-server.compose.yaml) |

A web app and a job register nothing in the engine: they are your product's infrastructure. A model server is used
through a **model profile**, like any model.

**A machine does not scale to zero.** It costs money every hour it is on, and its disks cost money when it is off.
Section 8 is about that.

## 1. Two layers, kept apart

- **The host-neutral layer**: a `Dockerfile`, a `compose.yaml` and the small file the container runs. Nothing in
  them names Google.
- **The Google layer**: two Python scripts. One runs on your laptop and calls `gcloud` with argument lists, to create
  the service account, the disk, the machine, the secret and the firewall rule. The other runs on the machine at
  every start: it mounts the disk, reads the secret and starts Compose.

A product on another cloud, or on a customer's server, replaces only the second layer. Keep it that way: no
`gcloud`, bucket address or project id inside an image or the Compose file. Pass what the app needs as settings.

**On another cloud or your own server (not tested by us).** The first layer should run unchanged on any Linux
machine with Docker Compose: give it a settings file and a data folder, then
`DATA_DIR=/your/data ENV_FILE=/your/settings.env docker compose --env-file /your/settings.env -f deploy/compose.yaml
up -d --wait`. What you replace is what `machine.py` marks GOOGLE (where the settings come from, which disk, where a
result is copied) and all of `provision.py`. For a GPU, add `-f deploy/compose.gpu.yaml` once the machine has
NVIDIA's driver and container toolkit. We have run these files on Google Cloud and on a laptop's Docker only.

## 2. Which project and account a command reaches

There are **two separate sign-ins**, and they can point at different accounts and projects:

- **The `gcloud` tool** uses its own active account and project. `gcloud config list` prints both; check before every
  deploy. It does **not** read `GOOGLE_APPLICATION_CREDENTIALS`.
- **Your code** (the Google client libraries) uses Application Default Credentials: the key file named by
  `GOOGLE_APPLICATION_CREDENTIALS` if set, otherwise what `gcloud auth application-default login` stored, otherwise,
  on a Google machine, the service account attached to it.

So a script that shells out to `gcloud` and a Python call beside it can act as two different identities. Rules:

- **Never write a project id, a zone or an account into a script.** Read them from settings and pass `--project` and
  `--zone` on every `gcloud` call, so the tool's stored default cannot decide.
- **On the machine, use only the attached service account.** Copy no key file to it.
- **Creating is not granting** **(measured)**. An account that can create a machine, a disk and a secret may still be
  refused when it grants a role or opens the tunnel. Our first run was refused at both; the web-app recipe lists the
  three permissions a person needs.
- **Quota is per project and per region.** Before planning a GPU, read it:
  `gcloud compute regions describe <region>` lists each limit and its use. New GPU quota can take days to be granted.

## 3. The data disk outlives the machine

- **Stores write to a disk of their own**, never the boot disk. Create it first, then attach it.
- **Attach it with `auto-delete=no`.** The default is `yes`: without it, deleting the machine deletes the data.
- **Mount it by its stable name** (`/dev/disk/by-id/google-<device-name>`), never `/dev/sdb`: letters change between
  starts.
- **Format only when the disk holds no filesystem.** A start-up step that formats on every start erases the data on
  the second start. Create each thing on every start and accept "already there" **(any host)**.
- **Each store gets its own folder on that disk**, mounted into its container, with a log beside its data.
- **Back up before you rely on it**: a store's own online backup, copied to a bucket. A disk is one copy.

## 4. Secrets

- **Keep each secret in Secret Manager.** The machine reads it at start with its attached service account:
  `gcloud secrets versions access latest --secret=<name>`.
- **Grant access on each secret, not on the project.** The account reads the secrets it was given and no others.
- **Never put a secret in the machine's metadata or its start-up script.** Anyone who can view the machine can read
  those.
- **Write what you read to a file only root can read**, and hand it to Compose as an `env_file`. No secret literal in
  the Compose file, the Dockerfile, the script or the image.

## 5. The service account

- **One account per deployment**, created for it. Never the project's default compute account, which is shared by
  everything else in the project.
- **Only the roles it needs**: read its secrets, read and write its own bucket, write logs. Never Editor or Owner.
- **Give the machine the broad `cloud-platform` scope and let the roles do the restricting.** The older narrow scopes
  are a second, hidden permission system: a role you granted then appears not to work.

## 6. The network

- **A store publishes no port.** In the Compose file a store has no `ports:` entry; the app reaches it by its service
  name on the Compose network. Keep the app addressing each store by host and port, so a store can move to another
  machine with no code change.
- **The app listens on the machine's loopback only** (`127.0.0.1:<port>`), by default.
- **Reach it through Google's identity-aware tunnel**: `gcloud compute ssh <machine> --tunnel-through-iap`, with the
  port forwarded. It needs one firewall rule, for port 22 from Google's tunnel range, and the tunnel role for each
  person. No rule opens anything to `0.0.0.0/0`.
- **A public address is a separate, deliberate step**: a reverse proxy with HTTPS in front of the app, and a firewall
  rule for 443 only. Off by default.
- **Going out is a different question from coming in.** A machine with no external address cannot fetch images or
  packages unless the network has a NAT gateway. Decide which you have before the first build hangs.
- **Run the work beside the store** **(measured)**. Writing to a store on the machine from a laptop far away took
  713 ms a request, which made a bulk ingest take days instead of hours. A job runs on the machine.

## 7. Build, start, stop

- **Size the boot disk for three images and a fifth free** **(measured)**. A deploy holds the image that is running,
  the new one and the build cache at the same time, and Docker empties the build cache once less than a fifth of the
  disk is free. On a 50 GB standard disk a 22 GB image took 25 minutes to write, the second deploy filled the disk
  and failed, and the cache it lost meant every dependency was installed again. The template's default is a 200 GB
  SSD, and a deploy removes the image it replaced.
- **A GPU is one setting** **(measured)**: `GPU=nvidia-l4` with a machine type that takes it. The start-up script
  installs the driver Ubuntu has already built for the machine's kernel, loads it, and installs NVIDIA's container
  toolkit; Compose then adds [`templates/compose.gpu.yaml`](templates/compose.gpu.yaml) on top of the main file, which
  itself asks for no GPU and so still runs on a laptop. A zone can have none free (`STOCKOUT`): the data disk ties
  the machine to its zone, so retry before moving.
- **Build the image on the machine, from the lock file.** A developer's laptop may be ARM while the machine is x86;
  an image built on one does not run on the other. Dependencies install where the container's interpreter looks,
  from the lock **(any host)**.
- **Send the source as one archive** **(measured)**: `git archive`, copy, unpack. A private repository cannot be
  cloned from the machine without giving it a key, and copying thousands of small files one by one is very slow.
- **Wait for a store to answer, not for its port to open** **(any host)**: a health check on each store, and the app
  starting only when each is healthy.
- **Stop what you started, with time to finish** **(any host)**: give each store a stop grace period long enough to
  close its files. The machine allows only a limited time at shutdown, so stop Compose yourself before stopping the
  machine, and prove a clean stop from the next start's log.
- **A command sent over `ssh` runs a script that is already on the machine** **(measured)**. An inline
  `pkill -f <name>` matches the `ssh` command that carries it and kills its own session. And `~` is not expanded in a
  command passed this way: write `$HOME`.

## 8. Cost

- **A stopped machine still pays for its disks and any reserved address.** Only deleting ends the cost.
- **A GPU machine left on is the main way to waste money here.** A model server stops its own machine after a set
  idle time; a job's machine stops when the job exits.
- **Label everything a deployment creates** with one label, and list by that label to see what exists and to tear it
  down. Deleting is its own command, run on purpose, never part of a deploy.

## 9. Guard the files with tests that parse them

A deploy file is read by nobody until it breaks. Guard each decision whose wrong answer only a deployment shows: the
data disk attached with `auto-delete=no`, no store with a `ports:` entry, the app bound to loopback, a health check
and a stop grace period on each store, every image pinned to a version, no secret literal, no project id, no Editor
or Owner role, no rule for `0.0.0.0/0`. [templates/gcp_guards.py](templates/gcp_guards.py) checks each of
these; copy it beside your tests. **Parse the Compose file as YAML and the script as an AST; never search the
text. Break each guard and watch it fail** before trusting it.

## 10. Verify the deployment, not the test suite

After every deploy, exercise the deployed thing itself and stop at the first failure: the app's root serves the real
front end, a route reaches each store separately, a write is read back; a job's result exists and holds what it
should; a model server answers a real call through its profile. Then stop and start the machine once, and check the
data is still there.

## Checklist

```
[ ] `gcloud config list` names the account and project you meant; --project and --zone on every call
[ ] no project id, zone, account or bucket address in the image or the Compose file
[ ] GPU quota read for the region before planning one
[ ] a data disk of its own, attached with auto-delete=no, mounted by its stable name, formatted only when empty
[ ] each secret in Secret Manager, access granted per secret; none in metadata, files in git, or the image
[ ] a service account made for this deployment; no Editor or Owner; no key file on the machine
[ ] no store publishes a port; the app on loopback; reached through the tunnel; nothing open to 0.0.0.0/0
[ ] the image built on the machine from the lock; the source sent as one archive
[ ] each store has a health check and a stop grace period; Compose stopped before the machine
[ ] everything labelled; the model server stops itself when idle; deleting is a separate command
[ ] guards parse the files, each proved to fail
[ ] the deployment exercised after the deploy, and once more after a stop and a start
```
