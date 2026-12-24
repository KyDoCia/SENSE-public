# SENSE — External ecosystem adoption decision (2026-10-19)

**Principle:** SENSE is a universal hybrid multi-agent system. External repositories are references or optional adapters; they do not define its architecture. This document is an initial README-level assessment, **not** a code, security, or legal audit. Do not vendor or install code based on this assessment alone.

## Adoption matrix

| Reference | Valuable capability | SENSE-owned interface | Avoid | Priority |
| --- | --- | --- | --- | --- |
| mksglu/context-mode | selective context/tool-output interception | Context Gateway | mandatory runtime coupling; code copying before ELv2 license review | P0 |
| paperclipai/paperclip | multi-agent governance, task lifecycle, budgets | Task Orchestrator | company hierarchy and full UI as prerequisite | P0 |
| stablyai/orca | isolated worktrees, supervised parallel agents | Execution Sandbox / Provider Adapter | IDE-specific core | P1 |
| obra/superpowers | staged planning, TDD, independent review | Quality Pipeline | mandatory heavyweight workflow | P1 |
| mattpocock/skills | focused composable engineering skills | Skill Registry | duplicate commands and global prompt bloat | P1 |
| addyosmani/agent-skills | quality gates and engineering lifecycle | Quality Policy / Evaluation Harness | copying every skill without testing | P1 |
| DietrichGebert/ponytail | minimal diffs, anti-overengineering | Scope Optimizer | simplification that hides regressions | P1 |
| anthropics/claude-plugins-official | plugin manifests, discovery, lifecycle | Provider-neutral Plugin Registry | Claude-only assumptions in core | P2 |
| cathrynlavery/diagram-design | technical diagrams | Optional Visual Documentation Agent | graphics stack in core | P3 |
| morluto/rea | authorized reverse engineering and evidence | Optional REA Adapter | unsandboxed execution and unauthorized targets | P1 gated |

## Unified architecture

- **Control plane:** orchestrator, task DAG/state, agent registry, least-privilege permissions, approvals, budgets, audit.
- **Execution plane:** isolated workspaces/worktrees, provider adapters, tools, timeouts, cancellation, retries and independent verification.
- **Knowledge plane:** bounded context retrieval, experience registry, provenance, contradictions and confidence.
- **Capability plane:** opt-in skills, optional REA and diagram adapters, portable manifests.
- **Evaluation plane:** correctness, runtime validation, regressions, cost/tokens, wall time, recovery and quality.

The system must work with one agent; multiple agents are activated only when justified by expected quality or throughput. Agents may delegate within intersected permission sets only. Human approvals gate high-impact effects.

## Merge policy

1. Assess source license and transitive dependencies. Preserve attribution and required notices. ELv2 for context-mode needs explicit compatibility review before copying code.
2. Define a provider-neutral SENSE contract and acceptance tests before implementing an adapter.
3. Prefer small independent implementations or permitted adapters over whole-repository merges.
4. Feature flags default off for invasive integrations; isolate runtime and secrets.
5. Benchmark each capability against a no-SENSE baseline on representative tasks.
6. Accept only changes with measured benefit, maintainability and reproducible tests.
7. Record provenance and upstream revision for adopted ideas or code.

## Execution order

P0: task/agent manifests, permissions, dispatcher and context budget baseline.
P1: worktree isolation, independent reviewer/tester, quality gates, experience persistence, REA sandboxed adapter.
P2: provider-neutral plugin discovery, targeted optimizers and evaluations.
P3: diagram skill and other optional domain capabilities.

## Status

Design decision only. No external repository has been merged, vendored, installed or run by this document. Runtime components and integration tests remain future work.
