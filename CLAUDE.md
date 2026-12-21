# Agent Instructions

This repository is an ELT experimentation workspace. Treat the current implementation as a disposable starting point: inspect it for useful ideas, but do not assume its stack, architecture, naming, or patterns are requirements. Preserve existing user changes unless a task explicitly asks to replace them.

## Read the docs first

Before planning or implementing work, read the relevant files in `docs/`:

1. `docs/overview.md` for project purpose and scope.
2. `docs/architecture.md` for current system shape and boundaries.
3. Relevant experiment records under `docs/experiments/` when comparing approaches.
4. The matching feature brief under `docs/features/` for requested feature work. New feature proposals must start from `docs/features/FEATURE_TEMPLATE.md`.
5. The relevant `batch/<stack-name>/README.md` or `stream/<stack-name>/README.md` for pipeline-specific behavior and setup.

If docs and code disagree, identify the disagreement and treat the code as evidence of current behavior, not automatically as the desired design. Update docs when an implementation changes the documented state.

## How to work here

- Keep experiments small enough to compare and explain. Make the question, setup, result, and limitations explicit.
- Do not impose a production architecture unless the experiment or feature asks for production concerns.
- For alternatives, compare relevant tradeoffs such as correctness, replayability, operational effort, performance, cost, and complexity.
- Record meaningful experiment inputs and outcomes in `docs/experiments/` so results can be reproduced and compared. Include failed or inconclusive results.
- Before implementing a feature, make sure its brief states the problem, goals, non-goals, constraints, acceptance criteria, and open questions. If a brief is incomplete, fill it in from available context and call out assumptions.
- Keep secrets and private source data out of the repository. Use placeholders in examples.
- Do not add or run tests unless the user asks for tests or verification. When asked to verify, use the narrowest relevant checks and report what ran.

## Response expectations

Summarize the decision or change, note important tradeoffs, and link relevant docs or files. Distinguish observed results from assumptions and proposed next steps.
