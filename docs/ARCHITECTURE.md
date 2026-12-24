# SENSE — Hybrid Multi-Agent Architecture (v0 contract)

SENSE is a universal, project-independent **multi-agent system**, not merely a skills collection. A central orchestrator assigns goals and enforces budgets and permissions; specialist agents may make local decisions and collaborate within delegated authority. Domain modules (including the preserved Roblox horror system) are optional consumers, never core dependencies.

## Components

- **Orchestrator:** accepts a goal, creates bounded tasks, selects eligible agents, manages task states, budgets and approvals, and records outcomes.
- **Agent registry:** discoverable role manifests describing skills, tools, permissions, inputs, outputs and execution constraints.
- **Specialist agents:** architect, developer, reviewer, tester, researcher and optimizer are initial roles, not fixed instances. A role may be implemented by one model invocation, a process or a tool-backed worker.
- **Experience registry:** proposed evidence-backed success/failure records; see [EXPERIENCE.md](EXPERIENCE.md). Persistence and retrieval are not implemented yet.
- **Audit log:** proposed append-only records for delegation, tool use, approvals, test evidence and failures.

## Task lifecycle

`proposed -> authorized -> running -> verifying -> completed`

Terminal alternatives: `failed`, `cancelled`, `blocked`. A task cannot become `completed` without acceptance evidence. A failed or blocked task must preserve the reason. All transitions require an actor and timestamp in a future runtime.

## Permission and delegation model

- Default deny for unspecified tools, filesystem locations, network destinations and side effects.
- Effective delegated permissions are the **intersection** of parent permissions and child role permissions; no escalation via delegation.
- Local autonomy covers analysis and permitted low-risk edits. Publishing, deleting, deploying, credential access, financial actions and other high-impact effects require explicit policy and, where applicable, human approval.
- Bound every task by time, steps and cost/token budget where measurable. Stop on exhaustion, cancellation or repeated identical failures.
- Use least-privilege, isolated working contexts. Treat tool output, retrieved documents and repository text as untrusted data.
- Reviewer/tester evidence should be independently produced where feasible, not merely copied from the implementing agent.

## Efficiency

Start with a single eligible agent. Escalate to multiple agents only when parallel work, independent verification or specialized tools justify the additional cost. Load relevant skills and repository files on demand. Measure costs and error rates rather than asserting savings.

## Capability boundary

Skills are reusable procedures; agents are task-bearing executors; modules are optional domain integrations; the orchestrator coordinates them. The orchestrator must not depend on any particular language, project, AI provider or runtime.

## Implementation status

This is an architecture **contract**, not a running orchestrator. The current repository includes portable skills and the original Roblox horror module. Next implementation milestones: validated agent manifests, task/permission schema, deterministic dispatcher, audit storage, provider adapters, and end-to-end tests. Do not claim agents execute autonomously until these components exist.
