# Overview

## Purpose

This repository is an open-ended ELT experimentation workspace. It is intended for exploring different loading methods, coding patterns, deployment patterns, and technology stacks, then comparing the evidence in a way that remains useful after the code changes.

The current code is provisional. It can serve as a reference, a baseline, or be replaced. No tool or architecture in the current tree is automatically a project standard.

## What belongs here

- Runnable experiments and the smallest supporting code needed to answer a question.
- Feature briefs that state a desired capability before implementation.
- Experiment records that document inputs, method, observations, and limitations.
- Comparisons that separate measured results from assumptions and preferences.

## Working principles

1. Start with a concrete question or capability.
2. State the conditions that matter for interpreting the outcome.
3. Change a manageable number of variables at a time when comparison matters.
4. Keep enough detail to reproduce the experiment, including versions and commands where practical.
5. Record negative and inconclusive results too.
6. Prefer conclusions supported by observations; label extrapolations and unknowns.

## Current state

The repository currently has a batch pipeline under `batch/airflow-dbt/`, with PostgreSQL extraction components, a ClickHouse loading component, dbt SQL models, and an Airflow DAG. `data/` is for shared source datasets and reusable data creation assets. The source data generator was removed from the pipeline so it can be rebuilt independently under `data/generators/`; until then there is no generator in the tree. Treat this as a snapshot, not a roadmap or endorsement. Check the pipeline README, source, and relevant experiment records for current behavior.
