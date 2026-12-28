# Deploying on Google Cloud: plan and ledger (GD)

Status: plan agreed 2026-12-28; GD-1 done; GD-2 done; GD-3 done; GD-4 done; GD-5 done; GD-6 done. The workstream is complete. Scope: what a product on the engine needs to run on Google Cloud, and, with
the same files, on any other cloud's virtual machine or a customer's own server. It sits beside the Modal recipe
(`docs/specs/modal-deployment/plan.md`, ADR-0149) and covers the same three shapes:

1. **a web app**: a product's backend and built front end, with its stores;
2. **a job**: something that runs to completion and exits (an ingest, an eval, a backfill);
3. **a model server**: an LLM on vLLM, on a GPU.

**Deadline.** Our Google Cloud credits end on 2026-12-31, so every live gate (GD-3, GD-4, GD-5) must be run by then. The
written parts can finish after.

## Where we are (checked 2026-12-28, read only)

- The command-line tool is signed in as the service account we already use, on the project named in `.env`.
- GPU quota in `us-central1` is already granted: 16 L4, 16 A100, 8 T4. Nothing needs requesting.
- Compute Engine, Secret Manager, Artifact Registry, Cloud Run and Cloud Storage are enabled.
- Five stopped virtual machines from earlier work exist in the project. This work does not touch them.
- The engine has no Google Cloud recipe. What exists is a memory note of how we ran a bulk ingest on a virtual machine by
  hand.

## Decisions proposed (one ADR, GD-1)

- **A second shipped skill, `deploying-on-gcp-for-engine-products`.** ADR-0149 kept one skill "until a second host
  exists"; this is the second host. The rules ADR-0149 marked "(any host)" are linked from the Modal skill, not copied.
- **The unit is a virtual machine running Docker Compose, not Cloud Run.** One Compose file describes the app and its stores
  (ArcadeDB, PostgreSQL, Valkey). The same file runs on a virtual machine in any cloud and on a customer's own server, so
  one recipe covers "runs where the customer's data is". Cloud Run suits only the stateless app and is left for later.
- **Two layers, kept apart.** The host-neutral layer is a `Dockerfile` and a `compose.yaml`. The Google layer is one
  Python script that calls `gcloud` to create the service account, the disk, the virtual machine, the secrets and the
  firewall rule. A product on another cloud replaces only the second.
- **Data lives on its own disk**, never the boot disk, and that disk is not deleted with the virtual machine.
- **Secrets come from Secret Manager at start**, read by the virtual machine's own service account. No key file and no
  `.env` is copied to the machine.
- **The service account has only the roles it needs** (read its secrets, read and write its bucket, write logs). Never
  Editor or Owner.
- **No store port is open to the Internet.** Stores listen inside the Compose network only. The app is reached through
  Google's identity-aware tunnel by default; a public address with HTTPS is a documented option, off by default.
- **The image is built on the machine from the lock file**, so nothing depends on the developer's laptop (ours are ARM,
  the machines are x86).
- **A virtual machine does not scale to zero.** The recipe gives start and stop commands, and the model server stops
  itself after a set idle time, since a GPU machine left on is the main way to waste money here.
- **No new engine API.** As with Modal's web app and job, these are the product's infrastructure. The model server is used
  through a model profile like any model; GD-5 first confirms the public API can already register a profile for a
  served address, and asks before adding anything if it cannot.
- **Guards parse, never search text**: the Compose file as YAML, the script's AST. Each guard is planted broken and
  seen to fail.

## Method

- Every test resource is named `aw-gd-*`, created in the project from `.env`, and deleted at the end of its gate, with the
  deletion listed.
- Before each live gate: the exact resources, the hourly price and the expected total are stated, and we wait for a yes.
- What is deployed in the live gates is a minimal product over the engine built from the `acumenwright` branch, as in MD-3.
- Expected spend for all three gates: under 10 US dollars (a 4-CPU machine at about 0.13 an hour; an L4 machine at about
  0.85 an hour).

## Ledger

| Id | Task | Acceptance (verify) | Status |
|---|---|---|---|
| GD-1 | The skill's base `SKILL.md` (pick the shape; the two layers; which project and account a command reaches; the disk; secrets; the service account; the network; start and stop; cost; guards), the ADR, the skill registered as shipped and linked, named in `CLAUDE.md` | shipped-skills and doc-reference tests pass; `uv build` carries the skill | done (2026-12-28: the skill, sections 0-10 and a checklist; `gcloud` flags confirmed from the tool's help; ADR-0173; rules not yet confirmed by a deployment are marked as such in the skill) |
| GD-2 | Web app and stores: `resources/web-app.md`; templates `Dockerfile`, `compose.yaml`, `serve.py`, `machine.py`, `provision.py`; guards and their tests | guards pass on the templates; each fails when its rule is planted broken | done (2026-12-28: `resources/web-app.md`; five templates and `gcp_guards.py`; `tests/arch/test_gcp_templates.py`, 38 planted rules each bite; Docker Compose accepts the Compose file and every pinned image tag exists; nothing deployed yet) |
| GD-3 | Live: deploy the minimal product; walk it (root, each store, a write, a read back); stop and start the machine and show a clean shutdown and the data kept; redeploy; delete the test resources | the walk passes; times recorded; nothing named `aw-gd-*` left | done (2026-12-28: a minimal product over the engine with three stores; first run on a laptop's Docker, then on `aw-gd-vm`; the walk passed (title, deep link, a write and a read on each store); first deploy 33 min (22 GB image, 25 min writing it to a 50 GB standard disk), code-only redeploy 57 s; stop 76 s, start to healthy 112 s, data kept and clean shutdown logged by each store; no port answered on the public address; refused twice for missing permissions (granting the secret, the tunnel), both then granted by the user; five template fixes from the run: the tool's error shown, `grant` its own command, a health check on the app, the permissions listed, a larger faster boot disk (untimed). The machine is stopped and the `aw-gd-*` resources are kept for GD-4) |
| GD-4 | Job: `resources/job.md` and a template (X/N progress to a log on the disk, result to the bucket, resume per item); guards; live run on the GD-3 machine before it is deleted | guards bite; the result is in the bucket; a rerun does only what is left | done (2026-12-28: run on a new machine, 8 CPUs, one L4, 200 GB SSD boot disk, on the GD-3 data disk grown to 100 GB. Run 1: 11/12 done, 1 planted failure; run 2: 1 to run, 12/12; result and progress log in the bucket; `--then-stop` powered the machine off. Found and fixed: the 50 GB boot disk filled at the second deploy (default now 200 GB SSD, a deploy removes the image it replaced); the job's `command` was replaced by the run id (now `entrypoint`, guarded); `job-status` now shows a run that never started. Added: `GPU=` option, `compose.gpu.yaml`, driver and toolkit install, data disk growth. 49 planted failures bite.) |
| GD-5 | Model server: `resources/model-server.md` and a template (vLLM on an L4 machine, idle stop, a model profile); guards; live: one real call through the profile, the idle stop seen, resources deleted | the call answers; the machine stops itself; nothing left | done (2026-12-28: `Qwen/Qwen3.8-27B-FP8` on one A100 40 GB, `a2-highgpu-1g`, in `us-central1-f` after two zones were out of stock. The model was chosen with the user: `Qwen4-35B-A3B` needs 39.7 GB and fits neither an L4 nor this card. Healthy 10 minutes after the deploy began; 4.6 GiB of cache, 4.76 requests of 16K at once; a chat call, a typed call and eight at once answered through a profile registered with the public API, so no engine change; without the key 401; the machine turned itself off 13.5 minutes after the last call at a 10-minute limit; a restart answered in about 5 minutes with no download. The start-up script installed the GPU driver on a blank machine. Added: `model-server.compose.yaml`, `COMPOSE_FILES`, the idle stop, 9 planted failures. All thirteen `aw-gd` test resources deleted after the gate, with the user's approval; nothing named `aw-gd` is left.) |
| GD-6 | Docs: `docs/configuration.md`, the domain-adaptation guide and the starter template name the skill; a short note on running the same Compose file on another cloud or an own server, marked untested there | doc-reference tests pass | done (2026-12-28: `docs/configuration.md` gained a section on a model server you run yourself; the domain-adaptation guide and the starter template name the skill; the skill's section 1 says how to run the first layer on another host, marked not tested by us) |
