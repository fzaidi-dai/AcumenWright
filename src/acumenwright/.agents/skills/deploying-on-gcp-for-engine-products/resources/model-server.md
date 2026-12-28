# Recipe: an open model served by vLLM, on a Google Cloud machine with a GPU

An open-weight model behind vLLM's OpenAI-compatible server, on its own machine, used by your code like any other
model: through a model profile. Read the skill's `SKILL.md` and [the web-app recipe](web-app.md) first: the model
server is created, deployed, stopped and started by the same two scripts.

The template is [`templates/model-server.compose.yaml`](../templates/model-server.compose.yaml): one service, the
pinned vLLM image, the weights on the data disk. It is a deployment of its own, with its own name, machine, data disk,
secret and service account.

**Deployed once by us** (2026-12-28): `Qwen/Qwen3.8-27B-FP8` on one A100 40 GB (`a2-highgpu-1g`, 12 CPUs, 85 GB).
The figures below are from that one deployment: a direction, not a target.

## What we measured

| | Measured |
|---|---|
| The start-up script on a blank machine (Docker, the GPU driver, the container toolkit) | finished within 2.5 minutes |
| First deploy, from the command to the server healthy | 10 minutes: 4 pulling the image, 3 downloading 29 GB of weights, 3 loading and warming |
| GPU memory in use, of 40,960 MiB | 37,108 MiB at `GPU_UTIL=0.95`; the weights took 28.8 GiB |
| Room left for the cache | 4.6 GiB: 78,064 tokens with an FP8 cache, 4.76 requests of 16K at once |
| A chat call through an engine profile, through the tunnel | 1.8 seconds |
| A typed call (tag-parsed) | 1.1 seconds, correct |
| Eight calls at once | 1.8 seconds for all eight, all correct |
| `/v1/models` without the key | refused (401) |
| The idle stop, at `IDLE_STOP_MINUTES=10` | the machine was off 13.5 minutes after the last call: the count starts at the first check after it, and checks are about 75 seconds apart |
| `start`, until the model answered again | about 5 minutes, 3 of them loading the weights from the disk; nothing was downloaded |

- **Size the model to the card before creating anything.** Weights plus the cache must fit `GPU_UTIL` of the card's
  memory. The same model on an 80 GB card had 42.9 GiB of cache; on this 40 GB card it has 4.6 GiB. Set
  `MAX_NUM_SEQS` to what fits and keep your callers below it.
- **A zone can have no GPU free.** Two zones answered `STOCKOUT` before the third created the machine. A deployment
  that has never run can go to any zone that offers the machine type; `up` creates the data disk before the machine,
  so each zone tried is left with an empty disk to delete.

## Use the template

1. Copy `templates/model-server.compose.yaml` to `deploy/model-server.compose.yaml` and commit it.
2. Write the deployment's settings file. It becomes the secret, so the key lives nowhere else:

   ```
   VLLM_API_KEY=<a long random string>
   MODEL=Qwen/Qwen3.8-27B-FP8
   SERVED_NAME=Qwen/Qwen3.8-27B
   KV_CACHE_DTYPE=fp8
   TOOL_PARSER=hermes
   REASONING_PARSER=qwen3
   MAX_LEN=16384
   GPU_UTIL=0.95
   MAX_NUM_SEQS=8
   ```

3. Create and deploy it under its own name:

   ```
   export GCP_PROJECT=... GCP_ZONE=... APP_NAME=yourmodel
   export MACHINE_TYPE=a2-highgpu-1g GPU=nvidia-tesla-a100
   export COMPOSE_FILES=deploy/model-server.compose.yaml IDLE_STOP_MINUTES=30
   python deploy/provision.py up model.env
   python deploy/provision.py deploy        # returns when the model answers /health
   python deploy/provision.py tunnel        # then the server is http://localhost:8000/v1
   ```

4. Register a model profile for it and use its id like any model id. No engine change is needed:

   ```python
   from acumenwright.api import profile_for, register_model_profile

   register_model_profile(profile_for("qwen3.8-27b-modal").model_copy(update={
       "model_id": "qwen3.8-27b-gcp", "base_url": "http://localhost:8000/v1",
       "api_key_env": "VLLM_API_KEY", "max_concurrency": 8}))
   ```

   The profile copied here carries how Qwen is called on vLLM (its thinking switches). Another model needs its own
   profile, with its structured-output method measured on that model.

## The shape

- **A deployment of its own.** The model server has its own `APP_NAME`, so its own machine, data disk, secret and
  service account, and it is stopped and started without touching the product. `COMPOSE_FILES` tells the machine
  which Compose file to run.
- **The weights on the data disk.** A machine deleted and created again, or a larger one, downloads nothing.
- **The key is the server's only gate, so it is required and it is not on the command line.** The Compose file refuses
  to start without `VLLM_API_KEY`, and vLLM reads it from its environment. `/metrics` and `/health` answer without
  the key, which is one more reason the port is bound to `127.0.0.1`.
- **Reached through the tunnel.** From a laptop, `provision.py tunnel`. A product on another machine in the same
  project reaches it the same way, or runs the model server's service in its own Compose file on a machine with a
  GPU, where the address is `http://vllm:8000/v1` and no port is published at all.
- **It turns itself off when idle.** With `IDLE_STOP_MINUTES` set, the machine checks once a minute what the server
  has been asked (`/metrics`). After that long with nothing asked and nothing running it stops Compose and powers
  off. A server still loading counts as busy; a server that failed to start does not, so a broken deploy does not
  keep a GPU on. `provision.py start` brings it back, and the server loads from the disk.
- **The vLLM image is pinned.** Move the pin as its own change, and check the new version has your model's parsers.

## Checklist (on top of `SKILL.md`'s)

```
[ ] weights + cache sized to the card; MAX_NUM_SEQS what fits; callers' concurrency below it
[ ] the key generated, in the settings file only; the profile names the variable that holds it
[ ] the weights under ${DATA_DIR}; the port on 127.0.0.1; the image pinned
[ ] IDLE_STOP_MINUTES set, and the machine seen to turn itself off
[ ] a profile registered for the model; one real call made through it
```
