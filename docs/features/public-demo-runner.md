# Feature: Public demo runner

- **Status:** Draft
- **Owner:** Yasa
- **Created:** 2026-12-24
- **Related experiments/issues:** none yet

## Problem

Pipelines in this repo are meant to be shown to other engineers and prospective employers. Right now, seeing a pipeline work means reading code or getting access to Airflow. Nobody outside the platform can watch a run end to end. There is also no way to compare two stacks on the same input.

## Goal

A single public web frontend where a viewer can:

1. Pick one or more pipelines (batch or stream) from this repo.
2. Start their own sample run, or several pipelines side by side on the same generated dataset.
3. Watch each run move through generate → extract → load → transform → cleanup, with per-stage status, timings, row counts, and sample rows.
4. See the run clean up after itself.

Limits must allow side-by-side comparisons but prevent spam and runaway cost.

## Non-goals

- A general-purpose orchestration UI, or a replacement for Airflow or Grafana.
- Viewer-supplied data, code, or free-form parameters.
- Accounts or logins for viewers.
- Keeping viewer results after cleanup, apart from aggregate run metrics.
- Production-grade multi-tenant isolation beyond what's needed for a low-traffic demo.

## Context and current behavior

- One pipeline exists: `batch/airflow-dbt/` (generator → PostgreSQL → extract → ClickHouse → dbt, orchestrated by an Airflow DAG). See its [README](../../batch/airflow-dbt/README.md).
- Target platform (separate repos `data-platform-manifests` and `data-platform-configs`): ArgoCD app-of-apps, Airflow with KubernetesExecutor and gitSync, CloudNativePG Postgres, the ClickHouse operator, MinIO, Grafana, cert-manager with Cloudflare, nginx ingress, Kyverno, and ExternalSecrets from Infisical.
- Gap: the Airflow gitSync repo in the manifests still points at the old `batch-elt-pipeline` repo name.
- Gap: the current pipeline has no notion of a per-run namespace or schema, and no teardown step.

## Proposed behavior

### Components

1. **Frontend:** one page that lists every registered pipeline. The viewer selects pipelines and a dataset size preset, then clicks Run. Each selected pipeline gets a progress lane, and the lanes sit side by side.
2. **Demo API (backend):** the only component exposed to the public. It enforces limits, creates a *demo session*, starts each run through that pipeline's adapter, and streams status to the frontend (SSE or polling). It holds all orchestrator credentials.
3. **Pipeline adapters:** the frontend and API must not be tied to Airflow. Each pipeline directory provides a small manifest plus an adapter that implements:
   - `start(run_id, dataset_seed, size_preset)`
   - `status(run_id)` → stages, each with state, start and end times, and row counts
   - `sample(run_id, stage)` → a few rows
   - `cleanup(run_id)` (idempotent)
4. **Shared generated input:** all runs in one session use the same `dataset_seed`, so a side-by-side comparison runs on identical data.
5. **Run isolation:** every run writes only to resources named with its `run_id`, such as a schema, database, bucket prefix, or topic.
6. **Cleanup, with three layers:**
   - a teardown step in the pipeline itself that runs even when earlier steps fail
   - the API calling `cleanup` when a run finishes or times out
   - a CronJob that sweeps any resource older than the maximum run TTL

### Limits (proposed defaults, to be tuned)

The unit is a **session**: one click of Run, which may start several pipelines at once.

| Limit | Proposed default | Purpose |
|---|---|---|
| Pipelines per session | all registered pipelines, hard cap 4 | Allows a full side-by-side comparison |
| Active sessions per visitor | 1 | Stops one person stacking runs |
| Sessions per visitor | 3 per hour | Stops repeated clicking |
| Global concurrent runs | 6, further sessions queue with a visible position | Protects the cluster |
| Global sessions per day | 50 | Ceiling on cost and load |
| Dataset size | presets only (S / M) | Bounded runtime and storage |
| Run timeout | 15 min, then forced cleanup | Stops stuck runs from holding resources |
| Bot check | Cloudflare Turnstile before a session starts | Stops scripted abuse cheaply |
| Kill switch | config flag that disables new sessions | Emergency stop |

A visitor is identified by IP plus a signed cookie. That's good enough for a demo; it isn't meant to stand up to determined abuse.

### Failure behavior

- If a pipeline fails, its lane shows the failed stage and an error summary. Cleanup still runs, and the other lanes carry on.
- If a request is rejected by a limit, the viewer sees which limit applied and when they can try again.
- If the API restarts mid-session, session state is kept in Postgres. The sweeper covers anything left behind.

## Constraints and assumptions

- **Data/source constraints:** only synthetic data from the generator, so there's no private data to leak.
- **Runtime/deployment constraints:** deployed through ArgoCD on the existing platform. The API and frontend are new apps in `data-platform-manifests`, and their secrets come from Infisical via ExternalSecrets.
- **Correctness, replay, or idempotency needs:** the same seed must produce the same generated data. `cleanup` must be safe to call more than once.
- **Security or privacy constraints:** no public access to Airflow, databases, or MinIO. The API calls the orchestrators with least-privilege credentials, and network policies limit what the demo namespace can reach.
- **Assumptions to validate:**
  - Postgres and ClickHouse on the platform can handle about 6 concurrent small isolated runs.
  - Airflow's REST API is reachable in-cluster and can start a DAG with run-specific config.
  - Stream pipelines can be framed as a bounded "run" (for example, emit N events, drain, and stop).

## Acceptance criteria

- [ ] A viewer with no account can pick two pipelines and start them together on the same seed, and see both lanes progress.
- [ ] Each lane shows every stage's state and duration, row counts in and out, and sample rows for the source and the final output.
- [ ] After a run succeeds, fails, or times out, none of its `run_id` resources remain within the TTL plus one sweep interval.
- [ ] A visitor starting a second session while one is active, or going over the hourly limit, is rejected with a clear message.
- [ ] When global concurrency is full, new sessions queue and show their position.
- [ ] The kill switch stops new sessions without affecting runs already going.
- [ ] Adding a pipeline needs only its manifest and adapter, with no frontend changes.

## Experiment plan (if applicable)

This is mainly infrastructure, not an experiment. But it makes later experiments cheaper: side-by-side runs on the same seed give comparable timings and row counts. Recorded metrics (stage durations, row counts, pass/fail) should be exported to Grafana so that comparisons in `docs/experiments/` can cite them.

## Risks and tradeoffs

- **Public trigger surface:** the main risk. It's mitigated by the limits, the bot check, the kill switch, and keeping credentials server-side.
- **Adapter abstraction too early:** with only one pipeline, the interface is a guess. Keep it minimal and revise it when the second pipeline arrives.
- **Shared infrastructure contention:** demo runs share Postgres and ClickHouse with other apps. A dedicated demo database or instance would be safer but cost more.
- **Alternative considered:** watching a scheduled run instead of starting one. It's safer and cheaper, but was rejected because viewers should run it themselves.

## Open questions

- What exact limit values to use? The defaults above are placeholders until load testing on the platform.
- Should dataset size presets be visible to viewers, or fixed?
- How does a stream pipeline fit the start/status/cleanup lifecycle?
- What's the public hostname, and should the frontend live on the existing website or stand alone?
- Should the frontend link to read-only extras (dbt docs lineage, a public Grafana dashboard) in the first version, or later?
- Which language and framework to use for the API and frontend? This is open; there's no preference yet.

## Implementation notes

Suggested build order. Each step is small enough to do or pair on separately:

1. Make `batch/airflow-dbt` run-scoped: take `run_id` and `seed` as DAG params, use per-run schemas, add a teardown task that always runs.
2. Fix the Airflow gitSync repo in the manifests and deploy the DAG.
3. Define the pipeline manifest and adapter interface, and write the Airflow adapter.
4. Build the demo API: sessions, limits, a Postgres state table, and status streaming.
5. Build the frontend lanes.
6. Add the sweeper CronJob and Grafana metrics.
7. Add Turnstile and the kill switch, then deploy publicly.
