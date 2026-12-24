---
name: implementation-assurance
description: Reduce coding rework by validating software changes with targeted tests, explicit acceptance evidence, regression checks, and honest handoffs. Use after implementation or when debugging repeated failures.
---

# Implementation Assurance

Goal: distinguish verified behavior from assumptions and catch regressions before handoff.

1. Convert the requested behavior into observable acceptance criteria. Include edge cases and invariants.
2. Identify affected contracts, callers, and data boundaries before changing code.
3. Apply the smallest safe patch. Preserve unrelated behavior.
4. Run the cheapest relevant checks first (format, lint, type/static checks, targeted tests), then broader suites when justified.
5. For a failed check: record the exact failure, identify the cause, fix it, and rerun the failed check plus any impacted regression checks. Avoid blind retry loops.
6. For behavior requiring a runtime or integration environment, perform that test if available. If unavailable, explicitly mark it **not verified**.
7. Report evidence using [verification matrix](references/VERIFICATION.md) only when the task benefits from a structured report.

## Rules

- Never infer successful runtime behavior from a clean build.
- Do not invent test results or imply a command ran when it did not.
- Separate code review, static validation, automated test, and manual runtime test.
- Validate server authority and untrusted client input for multiplayer/networked features.
- For Roblox: `rojo build`, StyLua, Selene, or Lune are useful where configured, but do not replace Studio playtesting.
- Escalate verification for security-sensitive, persistent-data, or destructive changes.
- Keep regressions and known limitations visible in the final handoff.
