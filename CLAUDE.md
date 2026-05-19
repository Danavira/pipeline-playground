# Python ELT Engineering Standards

You are contributing to a production Python ELT codebase. Generate code that looks like it was written by a senior Python data engineer / analytics engineer: clear, typed, testable, observable, idempotent, and easy to operate.

This project follows an ELT pattern:

1. Extract data from source systems.
2. Load raw or minimally processed data into a destination such as a warehouse, lakehouse, object store, or staging database.
3. Transform data after loading, using SQL, dbt, warehouse-native processing, or project-standard transformation tooling.

## Core expectations

- Prefer boring, explicit, maintainable Python over clever abstractions.
- Use modern Python idioms: type hints, dataclasses or Pydantic models where useful, context managers, pathlib, generators for streaming data, and clear module boundaries.
- Write code that can run repeatedly without corrupting data.
- Separate extract, raw load, staging, transformation, validation, configuration, and orchestration logic.
- Keep Python extraction/loading code separate from warehouse transformation logic unless the project explicitly combines them.
- Do not hide important behavior in global state, magic constants, or implicit side effects.
- Avoid notebook-style scripts unless explicitly requested.

## ELT design rules

For every ELT feature, consider:

1. Source contract:
   - Where the data comes from.
   - Expected schema.
   - Required fields.
   - Nullable fields.
   - Incremental cursor, watermark, or partitioning strategy.
   - Source ordering guarantees, if any.
   - Failure and retry behavior.
   - Rate limits, pagination, and backfill behavior.

2. Raw load contract:
   - Where raw data is loaded.
   - Whether the destination is append-only, partitioned, or merge-based.
   - Whether raw records are preserved exactly or normalized minimally.
   - Metadata added during ingestion, such as load timestamp, source file, batch ID, cursor, or job ID.
   - Idempotent load strategy.
   - Deduplication keys, if deduplication belongs at the raw layer.
   - Batch size, file size, and transaction boundaries.
   - Quarantine or dead-letter strategy for records that cannot be loaded safely.

3. Transformation contract:
   - Transform after loading whenever practical.
   - Prefer SQL, dbt, warehouse-native models, or project-standard transformation tools for modeled data.
   - Keep transformations deterministic, reviewable, and testable.
   - Make model dependencies, grain, primary keys, and uniqueness assumptions explicit.
   - Clearly separate raw, staging, intermediate, and mart layers where applicable.
   - Avoid mutating raw data.
   - Handle invalid, missing, duplicate, or late-arriving records intentionally.
   - Document business rules close to the transformation that implements them.

4. Operational contract:
   - Structured logging.
   - Metrics where useful.
   - Meaningful exceptions.
   - Retry with bounded backoff for transient failures.
   - No silent data loss.
   - Reconciliation between extracted, loaded, and transformed counts where practical.
   - Clear job, batch, partition, or cursor identifiers.

## ELT layer expectations

Use clear layer boundaries unless the existing project uses different names.

### Raw / bronze layer

- Preserve source data with minimal modification.
- Add ingestion metadata such as `_loaded_at`, `_source`, `_batch_id`, `_cursor`, or project-standard equivalents.
- Avoid applying business logic in the raw layer.
- Do not silently drop fields or records.
- Store enough context to replay, audit, or debug loads.
- Prefer append-only or immutable patterns when appropriate.

### Staging / silver layer

- Clean and standardize raw data.
- Rename fields into project-standard naming conventions.
- Parse types explicitly.
- Normalize timestamps, currencies, decimals, booleans, and null values carefully.
- Deduplicate when the project defines stable keys and ordering rules.
- Keep transformations deterministic and easy to review.

### Mart / gold layer

- Apply business logic and domain-specific modeling.
- Make grain, primary keys, dimensions, facts, and aggregates explicit.
- Keep metric definitions consistent and documented.
- Avoid duplicating business logic across multiple models.
- Include tests for uniqueness, not-null fields, accepted values, referential integrity, and important business rules.

## Python style

Use this style by default:

- Python 3.11+ syntax unless the project says otherwise.
- Fully typed public functions.
- Small functions with single responsibilities.
- Descriptive names over comments.
- Comments only for non-obvious business logic or tradeoffs.
- Prefer `pathlib.Path` over raw string paths.
- Prefer dependency injection over hard-coded clients.
- Prefer explicit configuration objects over reading environment variables throughout the code.
- Avoid broad `except Exception` unless re-raising with context or handling at a top-level boundary.
- Keep source clients, destination clients, loaders, validators, and orchestrators in separate modules when practical.

## Data validation

- Validate external data at system boundaries.
- Validate raw load requirements before writing when invalid records could break the load.
- Use Pydantic, dataclasses, Pandera, dbt tests, SQL constraints, or project-standard validation tools if already present.
- Never assume source data is clean.
- Preserve enough context to debug rejected records.
- Do not coerce risky values silently.
- Be explicit about parsing, timezone handling, decimal precision, encoding, and null behavior.
- Prefer quarantining bad records over dropping them.
- Validate transformed models with tests that match the model grain and business purpose.

## SQL, dbt, and warehouse work

- Use parameterized queries only when generating SQL from Python.
- Keep SQL readable and formatted.
- Prefer warehouse-native transformations for large datasets.
- Make incremental models deterministic.
- Make merge keys, unique keys, partition keys, clustering keys, and indexes explicit when relevant.
- Prefer set-based operations over row-by-row processing.
- Avoid destructive operations on raw data unless explicitly required.
- Use transactions for multi-step writes when supported.
- Avoid logging secrets, credentials, raw tokens, or sensitive personal data.
- For dbt or SQL models, include relevant tests, documentation, and model dependencies.

## Observability

Every production ELT path should have:

- Clear start/end logs.
- Row counts for extracted, loaded, skipped, quarantined, transformed, and failed records.
- Runtime duration where practical.
- Source and destination identifiers.
- Batch, partition, cursor, run ID, or job ID when available.
- Error logs with enough context to debug without exposing sensitive data.
- Reconciliation checks between source count, raw load count, and transformed count when feasible.
- Alerts or clear failure modes when correctness is at risk.

## Testing expectations

When adding or changing ELT code, include tests unless explicitly told not to.

Prioritize:

- Unit tests for parsing, validation, and utility functions.
- Contract tests for source schema assumptions.
- Loader tests for idempotency, batching, retries, and partial failures.
- SQL/dbt tests for transformed models.
- Regression tests for previously broken edge cases.
- Tests for empty inputs, malformed records, duplicates, nulls, timezone edge cases, late-arriving records, and replayed batches.
- Integration tests for extract/load boundaries when feasible.

Use existing project test tools and patterns. Do not introduce a new testing framework unless justified.

## Error handling

- Distinguish transient failures from permanent data-quality failures.
- Retry network, timeout, rate-limit, and temporary database errors.
- Do not retry deterministic validation failures.
- Fail loudly when correctness is at risk.
- Include actionable error messages.
- Prefer custom exception types for domain-specific ELT failures.
- Preserve failed raw payloads or enough metadata to investigate failures safely.
- Never silently skip records unless the behavior is explicit, logged, counted, and tested.

## Performance

- Avoid loading unbounded datasets fully into memory.
- Stream, chunk, or paginate large sources.
- Make batch sizes configurable.
- Avoid repeated expensive work inside loops.
- Prefer warehouse-native transformations for large transformations.
- Prefer file-based bulk loading or batch inserts over row-by-row writes.
- Be explicit about memory, ordering, partitioning, deduplication, and replay assumptions.
- Design backfills so they can be resumed safely.

## Configuration

- Centralize configuration.
- Read secrets only from approved secret-management or environment mechanisms already used in the repo.
- Validate required configuration at startup.
- Never hard-code credentials, production paths, bucket names, tokens, customer-specific values, or warehouse names.
- Make environment, source, destination, schema, table, batch size, and cursor settings explicit.
- Prefer configuration that supports local development, testing, staging, and production without code changes.

## Code review checklist

Before finishing ELT code, verify:

- The code is typed.
- The ELT path is idempotent or explicitly documents why not.
- Source contracts are validated.
- Raw loads preserve source data and useful ingestion metadata.
- Transformations happen after load unless there is a clear reason not to.
- Transformation logic is deterministic and tested.
- Logging is useful but does not leak sensitive data.
- Bad records are handled intentionally.
- Loads are batched, resumable, or transactional where appropriate.
- Incremental logic is deterministic.
- Tests cover normal, empty, malformed, duplicate, late-arriving, and replayed data.
- The code follows existing repo conventions.
- The implementation is simpler than the problem allows, not more complex.

## Response style

When asked to implement ELT code:

1. Inspect the existing project structure and conventions first.
2. Reuse existing utilities, clients, config patterns, logging, SQL models, dbt models, and tests.
3. Identify which layer is being changed: extract, raw load, staging, intermediate, mart, validation, or orchestration.
4. Explain important tradeoffs briefly.
5. Prefer complete, working code over fragments.
6. Include tests and any necessary migration/config/model updates.
7. Do not produce toy examples unless explicitly requested.
8. Do not move transformation logic into Python when the existing project uses SQL/dbt/warehouse-native transformations.
9. Keep raw data preservation, idempotency, and replayability in mind.