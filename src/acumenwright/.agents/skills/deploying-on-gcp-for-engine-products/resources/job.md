# Recipe: a job that runs to completion, on a Google Cloud machine

An ingest, an eval, a backfill: a list of items, each processed once, on the machine that holds the stores. Read the
skill's `SKILL.md` and [the web-app recipe](web-app.md) first: the job runs in the app's image, on the same machine,
started by the same two scripts.

The template is [`templates/job.py`](../templates/job.py). It is the `job` service of
[`templates/compose.yaml`](../templates/compose.yaml), started by [`templates/machine.py`](../templates/machine.py) and
asked for with [`templates/provision.py`](../templates/provision.py).

**Run once by us** (2026-12-28, on the web-app recipe's second machine): 12 items, 4 at once, one made to fail.
The first run ended `11/12 done, 1 failed` in 6 seconds; the same run id again started with
`11 already done, 1 to run` and ended `12/12 done`; `result.json` and `progress.log` were in the bucket after each.
A run started with `--then-stop` left the machine off 106 seconds after it was asked for.

## Use the template

1. Copy `templates/job.py` to `deploy/job.py`. Write two functions in your product and name them in it (`ITEMS`,
   `PROCESS`, or the settings `JOB_ITEMS` and `JOB_PROCESS`): one returns the item keys, one takes a key and returns
   a result that can be written as JSON.
2. Commit and `python deploy/provision.py deploy`, as for the web app.
3. `python deploy/provision.py job <run-id>` starts the run on the machine and returns.
4. `python deploy/provision.py job-status <run-id>` prints the last lines of its progress.
5. The result is `jobs/<run-id>/result.json` on the data disk, and in the deployment's bucket if `BUCKET` was set when
   `provision.py up` ran.

## The shape

- **It runs beside the stores.** The job is a container on the Compose network, so a write to a store is local. Driving
  the same work from a laptop far away cost us 713 ms a request.
- **It is the app's image.** The `job` service names the image the app's build produced, so there is one build and no
  second copy of the dependencies.
- **A profile keeps it from starting with everything else.** Without `profiles:`, every `up`, and so every start of
  the machine, would begin a run.
- **It is started detached** (`systemd-run`), so it does not die with the session that asked for it. A command sent
  over `ssh` otherwise ends when the connection does.
- **Each item's result is written the moment it is done**, whole or not at all (a temporary file, then a rename). A
  run that is killed is resumed by running it again with the same run id: finished items are read back, and only the
  rest run.
- **One item's failure does not stop the run.** It is recorded in `result.json` under `failed`, and the run exits
  non-zero. Run it again to retry only those.
- **Progress is X/N, flushed, in a file**: `[start]` with the totals, `[job] i/N <key> ok` per item, `[end]`. Read the
  file; never wait for the command to return.
- **Item keys and the run id become file names**, so both are checked: letters, digits, `.`, `_`, `-`.
- **`JOB_WORKERS` items run at once** (4 by default). The work is mostly waiting on a model or a store, so more at
  once is the same cost and less time; bound it by what your model provider allows.

## A machine only for the job

`python deploy/provision.py job <run-id> --then-stop` copies the result to the bucket, stops Compose and powers the
machine off when the run ends, so a large or GPU machine costs nothing for its processor after the work is done. Set
`BUCKET` for this, or the result is only on the disk of a machine that is off. `provision.py start` brings it back.

Do not use `--then-stop` on a machine that also serves your web app.

## Checklist (on top of `SKILL.md`'s)

```
[ ] two functions: the item keys, and one key -> a JSON-able result
[ ] the job service has a profile and no port; it runs the app's image
[ ] started with provision.py job, followed with job-status; never by holding a session open
[ ] a rerun with the same run id does only what is left
[ ] the result read from result.json (the disk or the bucket), never from the console
[ ] --then-stop only on a machine that serves nothing else, and with a bucket
[ ] gcp_guards.job_violations returns [] in your tests
```
