# Agent roles (proposed)

These are **role definitions**, not running agents. Each role can be implemented with a model, local tool or external worker after the runtime exists.

| Role | Responsibility | Default boundary |
| --- | --- | --- |
| Orchestrator | Plan, assign, monitor and authorize | No implicit write/deploy rights |
| Architect | Design contracts and scope | Read/plan |
| Developer | Implement bounded changes | Scoped workspace writes only |
| Interface Engineer | Design, implement, and validate usable and polished cross-platform interfaces via the optional Interface Engineering skill | Scoped UI assets and code; no implicit game/server authority |
| Reviewer | Independent review | Read-only |
| Tester | Run permitted checks and collect evidence | Test execution, scoped artifacts |
| Researcher | Investigate sources and unknowns | Read/research |
| Optimizer | Measure context, cost and retries | Read/measure |

Agent identities, allowed tools, delegated budgets and approval gates will be represented by versioned manifests in the runtime milestone. Additional agents are allowed; no fixed maximum is assumed.

See [architecture](../docs/ARCHITECTURE.md) and [experience contract](../docs/EXPERIENCE.md).
