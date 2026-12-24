---
name: scope-optimizer
description: Choose the smallest maintainable implementation and reuse existing capabilities; load for changes, refactors and performance work.
---
# Scope optimizer

Original SENSE procedure informed by Ponytail (https://github.com/DietrichGebert/ponytail).

1. Establish the requested behavior, constraints and acceptance checks.
2. Look for equivalent existing code first. If a reviewed current Graphify index exists, query it with a small budget; verify the result in source. Otherwise use scoped text search.
3. Prefer existing primitives or a direct change. Abstract only when real repeated use or a contract warrants it.
4. Keep safety, correctness and tests even when a shorter solution exists. Avoid speculative features, cleanup outside scope and unsupported performance claims.
5. Compare the diff with acceptance checks; capture measured cost only when an actual baseline exists.
