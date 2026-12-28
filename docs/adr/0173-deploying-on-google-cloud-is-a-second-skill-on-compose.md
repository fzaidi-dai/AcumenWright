# ADR-0173: Deploying on Google Cloud is a second shipped skill, on a virtual machine running Docker Compose

**Status:** accepted · **Date:** 2026-12-28 · **Related:** ADR-0149 (deploying on Modal), ADR-0134 (skill placement),
`docs/specs/gcp-deployment/plan.md` (GD)

## Context

The engine's only deployment recipe was for Modal (ADR-0149). A product delivered to a customer usually has to run in
the customer's own cloud account or on its own servers, and Modal is neither. ADR-0149 kept one skill "before a second
host"; Google Cloud is the second host.

## Decision

1. **A second shipped skill, `deploying-on-gcp-for-engine-products`**, covering the same three shapes: a web app with
   its stores, a job, a model server. The rules ADR-0149 marked "(any host)" are linked from the Modal skill, not
   copied.
2. **The host is a virtual machine running Docker Compose, not Cloud Run.** A product's stores need a disk and a
   private network, and one Compose file that holds the app and its stores also runs on another cloud's machine or a
   customer's server.
3. **Two layers, kept apart.** A `Dockerfile` and a `compose.yaml` that name nothing of Google's; and two Python
   scripts that do: one on the laptop that calls `gcloud` for the service account, the disk, the machine, the secret
   and the firewall rule, and one on the machine that mounts the disk, reads the secret and starts Compose. Another
   host replaces only the scripts.
4. **Safe by default**: data on a disk of its own that is not deleted with the machine; secrets read from Secret
   Manager at start; a service account made for the deployment with only the roles it needs; no store port published;
   the app on loopback, reached through the identity-aware tunnel; a public address only as a deliberate extra step.
5. **No new engine API**, as ADR-0149 decided for Modal's web app and job. A model server is used through a model
   profile.
6. **Guards parse the files** (the Compose file as YAML, the script as an AST), each proved to fail when its rule is
   broken.

## Consequences

A product can be deployed where a customer's data is, from a recipe and not from memory. A machine does not scale to
zero, so the skill has to say how a machine is stopped and what a stopped one still costs. The same Compose file is
expected to run on other clouds and on a customer's server, but that is untested until someone does it. Cloud Run,
which suits a stateless app with managed stores, is left for later.
