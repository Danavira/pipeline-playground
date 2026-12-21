# Stream pipelines

Create one directory per streaming pipeline, named for its technology stack using the same convention as `batch/<stack-name>/`: use a single tool name or combine names for a hybrid stack. Keep pipeline code, dependencies, tests, and deployment configuration together.

```text
stream/<stack-name>/
├── README.md             # purpose, event contract, run instructions
├── pyproject.toml         # dependencies and tool config, when applicable
├── src/                   # producer/consumer and pipeline-specific code
├── tests/                 # pipeline-specific tests and fixtures
├── infra/                 # broker, connector, and deployment configuration
└── Dockerfile             # optional pipeline image
```

Keep only relevant directories. Record delivery semantics, ordering, replay, schema evolution, and failure behavior in the pipeline README or a linked feature brief. Shared datasets and reusable generators belong under root `data/` when they are genuinely shared.
