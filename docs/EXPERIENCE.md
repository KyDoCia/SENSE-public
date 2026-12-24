# SENSE Experience Registry — contract (proposed)

This document defines a **portable evidence record** for future richer memory implementation. SENSE now has actual project-local SQLite persistence and retrieval for completed preflight evidence; see [workflow guide](AUTONOMOUS-WORKFLOW.md). The proposed broader schema below is not yet implemented.

## Experience record

```json
{
  "schema_version": 1,
  "id": "example-001",
  "capability": "implementation-assurance",
  "context": {
    "domain": "roblox",
    "language": "luau",
    "environment": "studio",
    "constraints": ["first-person camera"]
  },
  "observation": "Static checks passed but the body remained invisible at runtime.",
  "outcome": "failure",
  "evidence": ["manual Studio observation"],
  "verification": "observed",
  "lesson": "Static checks cannot verify first-person body visibility.",
  "scope": "First-person Roblox body visibility only",
  "counterexamples": [],
  "confidence": "medium",
  "supersedes": null
}
```

## Requirements for a future implementation

1. Record both successes and failures, including incomplete or inconclusive outcomes.
2. Separate raw observation from inferred lesson. Record the source of evidence and whether it was actually verified.
3. Index by capability, domain, environment and constraints; retrieve relevant records, not all records.
4. Never assume a domain-specific lesson applies universally. Require matching conditions or fresh validation.
5. Allow contradictory evidence, correction, versioning, deprecation and removal. Do not silently overwrite history.
6. Require human approval for high-impact automatic behavior changes and avoid storing secrets or personal data.
7. Measure usefulness through repeat-error rate, token usage, task completion and regressions against a baseline.

Future work: choose a storage format, implement schema validation, read/write APIs, relevance retrieval and regression tests. Until then, the registry is a design contract only.
