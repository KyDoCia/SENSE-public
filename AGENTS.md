# SENSE agent guidance

SENSE is universal and independent of any project, programming language, runtime, or AI provider. Its purpose is to host optional capabilities and reusable, evidence-backed experiences (positive and negative). 

The `skills/` directory contains portable agent skills; `docs/EXPERIENCE.md` specifies an evidence record.

Use Context Intelligence for bounded context and task planning, Implementation Assurance for verification, and Interface Engineering for professional UI/UX requests on any platform (especially Roblox). For interface changes, use the four native P0 commands described in docs/INTERFACE-ENGINEERING.md when relevant: screenshot analyze, layout, build and compare. Load only relevant skills; screenshot pixel statistics are not visual understanding, and an authored Roblox GUI must still be tested in Studio. Do not create cross-project abstractions from a single project's special case.

When capturing a lesson, state outcome, evidence, scope, counterexamples and confidence. Do not claim persistent learning, automated memory, or verified token savings without an implemented storage/retrieval mechanism and actual measurement.

Before reporting completion, list commands actually run and separate static checks, automated tests and manual runtime validation.

For new implementations use [Scope Optimizer](skills/scope-optimizer/SKILL.md) to reuse existing code, and [Engineering Review](skills/engineering-review/SKILL.md) for risky changes. Load [External Tooling](skills/external-tooling/SKILL.md) only for explicit Sculta, Graphify or model-adapter work. Never install global hooks or forward private source to an unapproved provider. Use the local ecosystem doctor to inspect availability without network calls.
