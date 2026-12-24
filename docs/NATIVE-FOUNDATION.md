# SENSE native foundation — first executable increment

Research inputs: mksglu/context-mode (ELv2) and paperclipai/paperclip (MIT). **No upstream source code is copied or installed.** SENSE defines its own minimal, dependency-free Python interfaces.

## Included

- `sense_core.Dispatcher`: registers agent handlers, routes tasks by capability and permission, denies missing authorization, and records status.
- `sense_core.ContextGateway`: selects relevant text snippets with a character budget and stable ordering.
- `tests/test_runtime.py`: six focused unit tests.

## Run locally

Requires Python 3.10+; from repository root:

```bash
python -m unittest discover -s tests -v
```

## Scope and limitations

This is **not** a full multi-agent orchestration server. There is a configurable CLI provider adapter, bounded thread pool, pending-job cancellation and optional JSONL audit/experience persistence. There is no durable transactional database, OS sandbox, approval UI, semantic index, running-job cancellation or independent evidence verification. The dispatcher accepts evidence strings from handlers; this is a protocol placeholder, not proof the claimed evidence is genuine. Character budgets are not token budgets. Context matching is simple lexical frequency, not retrieval-quality semantic search.

The six unit tests passed in an isolated local working directory on 2026-10-19. Repository CI, integration with Codex/Claude, and real-world benchmark results have not been established.

## Next

1. Add provider-neutral task/agent manifests and enforce tool permissions at execution boundaries.
2. Add persistence and a structured evidence schema with independently verifiable references.
3. Add a real adapter for a single agent harness and test in an isolated workspace.
4. Benchmark context cost, task completion, wall time and regression rate against a baseline.
