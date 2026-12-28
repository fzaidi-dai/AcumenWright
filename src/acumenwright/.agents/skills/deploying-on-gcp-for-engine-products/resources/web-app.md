# Recipe: a product's web app and its stores on a Google Cloud machine

A product's FastAPI app and its built front end in one image, and its stores (ArcadeDB, PostgreSQL, Valkey) as
services beside it, on one virtual machine, with every store's data on a disk that outlives the machine. Read the
skill's `SKILL.md` first: this recipe applies its rules to this shape and does not repeat them.

**Not yet deployed by us.** The templates are parsed and tested, and Docker Compose accepts the Compose file, but no
figure here is measured. The first deployment will replace this paragraph with what it found.

## The five files

| File | Runs | Names Google |
|---|---|---|
| [`templates/Dockerfile`](../templates/Dockerfile) | at the build, on the machine | no |
| [`templates/compose.yaml`](../templates/compose.yaml) | on the machine | no |
| [`templates/serve.py`](../templates/serve.py) | in the app's container | no |
| [`templates/machine.py`](../templates/machine.py) | on the machine, as root: at every start, at a deploy, before a stop | yes, in three marked functions |
| [`templates/provision.py`](../templates/provision.py) | on your laptop | yes |

Their guards are [`templates/gcp_guards.py`](../templates/gcp_guards.py).

## Use the templates

1. Copy the five files into `deploy/` in your repository. Replace `yourproduct` in the `Dockerfile` and set
   `APP_FACTORY` in `serve.py` (`"module:function"` returning your FastAPI app).
2. Write the container's settings to a file: `ARCADEDB_PASSWORD`, `POSTGRES_PASSWORD`, and the model keys your product
   calls with. Not your development `.env`: that carries every key you have, and values that are paths or ports on
   your machine.
3. `gcloud config list`, then set `GCP_PROJECT`, `GCP_ZONE` and `APP_NAME` and run
   `python deploy/provision.py up <settings file>`. It creates, in order: the service account, the secret holding
   the settings, the data disk, one firewall rule for the tunnel, and the machine. Run it again after changing a
   setting: each thing that exists is left alone, and the secret gets a new version.
4. Commit, then `python deploy/provision.py deploy`. It sends the committed source as one archive, builds the image
   on the machine and starts everything, returning when every health check passes.
5. `python deploy/provision.py tunnel`, open `http://localhost:8000`, and walk the deployment (below).
6. Copy `templates/gcp_guards.py` beside your tests and assert each of its four functions returns `[]` on your
   copies.

A staging deployment is another `APP_NAME` on the same commands: its machine, disk, secret and account are all
separate.

## The shape

- **One service per process.** The app and each store are separate services on the Compose network. The app reaches
  a store by its service name (`arcadedb`, `postgres`, `valkey`), given to it as a setting.
- **No store publishes a port, and the app publishes on loopback.** Do not rely on the firewall for this. A project's
  default network often already holds rules open to every machine in it; ours had rules for ports 22, 3389, 8888 and
  30000-50000 from anywhere, left by earlier work. A port that is never published cannot be reached through any of
  them. List yours: `gcloud compute firewall-rules list`.
- **The app starts when each store answers**: `depends_on` with `condition: service_healthy`, and a health check on
  each store that asks it something (ArcadeDB's ready address, `pg_isready`, `valkey-cli ping`).
- **The image, least-changing first**: the base, `uv` at the version that wrote your lock, the lock and the
  third-party dependencies, then your source with a check that it imports, then the built front end.
- **An engine that is not released yet travels as a wheel inside your repository** (`vendor/`), named under
  `[tool.uv.sources]`. A path outside the repository is outside the build and cannot be installed.
- **The front end is built in its own stage and served by the app**, after the app's own routes so the API wins. A
  path that is not a file gets `index.html`, so a deep link the front end routes itself loads.
- **The container does not run as root.**

## The stores

- **Each store's data is a folder under `DATA_DIR`**, the data disk's mount, owned by the user that store's image
  runs as. `machine.py` creates the folders with those owners at every start. Change `OWNERS` there if you change an
  image.
- **ArcadeDB**: at the version the engine is tested on; its databases, backups and log each in their own folder; a
  bounded heap (`ARCADEDB_HEAP`), or the JVM sizes itself to the whole machine and starves the others. After the
  store answers, your start-up should call `warm_vector_indexes(ws)` (`acumenwright.api`), so the first query does not
  load the indexes.
- **PostgreSQL**: the image creates the role and the database only when its data folder is empty. If the first start
  is cut off part-way, the folder is no longer empty and neither is created again; check for both once after the
  first start.
- **Valkey**: append-only file on, so the queue survives a restart.
- **With a managed database**, delete that service and its line under the app's `depends_on`, and pass the managed
  address as a setting. Guard with `stores=()` or the stores you kept.

## Settings and the secret

One secret holds the whole settings file. At every start `machine.py` reads it as the machine's own service account
and writes it under `/run`, which is held in memory, readable by root only. Compose reads it twice: to fill in the
`${...}` references in the Compose file, and as the app's `env_file`. So a changed setting needs
`provision.py up <file>` and then a restart of what reads it.

## Stopping and starting

- `python deploy/provision.py stop` stops Compose first, so each store has its own grace period to close its files,
  and then stops the machine. Stopping the machine alone leaves the stores to the machine's own shutdown, which
  allows less time.
- `python deploy/provision.py start` starts the machine; its start-up script mounts the disk, reads the settings
  again and starts what was deployed.
- **Prove a clean stop from the next start's log**: PostgreSQL says `database system was shut down at ...`, and
  ArcadeDB starts with no recovery.
- A stopped machine still pays for its two disks.

## Walk the deployment

After every deploy, through the tunnel, stopping at the first failure:

1. the root serves your real built front end (its `<title>`, not just a 200);
2. one read route per store, so a failure names the store;
3. a write, then a read of what was written;
4. `provision.py stop`, `provision.py start`, and the same read again: the data is still there.

## Checklist (on top of `SKILL.md`'s)

```
[ ] the five files in deploy/; yourproduct and APP_FACTORY replaced
[ ] a settings file for the container only, sent with provision.py up
[ ] no store with a ports: entry; the app on 127.0.0.1; the project's firewall rules listed and read
[ ] each store: pinned image, health check, stop grace period, its data under DATA_DIR
[ ] ArcadeDB's heap bounded; warm_vector_indexes at your start-up
[ ] an unreleased engine carried as a wheel inside the repository
[ ] deployed from a commit; walked through the tunnel; stopped and started once, the data still there
[ ] all four gcp_guards functions return [] in your tests
```
