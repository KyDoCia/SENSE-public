---
name: context-intelligence
description: Reduce context waste and planning churn during software tasks. Use when a request is ambiguous, touches an existing codebase, or repeatedly triggers broad repository reads and replanning.
---

# Context Intelligence

Goal: deliver the smallest verifiable change without losing necessary constraints. This is a procedure, not an autonomous memory service.

1. Restate the desired behavior in one sentence and identify the observable acceptance condition.
2. Inspect the repository entry points and narrow to likely affected paths; prefer filename/symbol search, then bounded reads. Do not dump the entire repository.
3. Reuse confirmed decisions and interfaces. Mark unknowns as unknown; do not assume earlier chat decisions exist in the repository.
4. Produce a short **task capsule**: goal, in-scope paths, invariants, acceptance checks, unresolved blockers. See [capsule template](references/CAPSULE.md) only when useful.
5. Implement one bounded increment. If requirements materially change, update the capsule rather than restart the full analysis.
6. Hand off a compact delta summary: files changed, decisions made, evidence, remaining risks.

## Rules

- Avoid speculative frameworks, speculative abstractions, and redundant summaries.
- Prefer existing code over new dependencies; a short solution is not necessarily a correct one.
- Read additional files only when an observed dependency or failed check justifies it.
- Never claim exact token savings without before/after measurement.
- Do not store secrets, credentials, or private user data in capsules.
- If a change has security or data-loss implications, prioritize correctness over context savings.
