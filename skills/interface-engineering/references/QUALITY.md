# SENSE Interface Quality Standard

Use this as a **review rubric**, not an excuse to produce excessive documentation. Not all criteria apply to every interface; mark N/A with reasoning.

## Critical release gates

A screen is not ready to be called functionally complete when any applicable gate fails:

1. **Behavior:** primary journey works, navigation and buttons are real, no impossible or dead-end states.
2. **Legibility:** the primary action and information hierarchy are understandable at actual display size; text is not clipped or obscured.
3. **Adaptation:** representative small/large viewports and relevant input methods work without losing essential actions.
4. **Safety:** user-facing controls do not falsely imply authorization, purchases, privacy or successful operations.
5. **Verification:** runtime/interactivity claims have observed or automated evidence; unavailable tests are explicitly marked unknown.

## Proportional craft checklist

### Visual system
- Clear primary/secondary/tertiary hierarchy; consistent spacing, alignment and typography.
- Purposeful color roles (surface, text, action, warning, error, success); adequate contrast in actual context.
- Reusable tokens/components where appropriate; no arbitrary visual inconsistencies.
- States and layering/elevation are clear; motion is restrained and meaningful.
- Visual references and assets are licensed or original; no unapproved asset copying.

### Interaction
- Discoverable primary action; meaningful affordances and hover/pressed/focus states where relevant.
- Navigation hierarchy is predictable; back/escape/cancel follows platform conventions.
- Loading, empty, error, retry, disabled, success and interruption states exist as needed.
- Input validation is understandable, preserves valid input, and prevents accidental repeat actions.
- Keyboard/gamepad/touch/mouse supported as relevant; focus is visible and recoverable.

### Content and accessibility
- Labels are concise and meaningful; icon-only controls have accessible names where supported.
- Important information is not encoded by color alone; contrast and text sizing are tested.
- Localization, text expansion, empty/dynamic content and long labels do not break layout.
- Avoid unnecessary flashing, forced motion, sound-only feedback or inaccessible gestures.
- Use relevant platform accessibility APIs and test with assistive technologies when applicable.

### Engineering
- Ownership and lifetime of interface state are explicit; subscriptions/listeners are cleaned up.
- No unbounded UI instantiation, excessive per-frame work, unnecessary animations or network calls.
- Server-backed actions handle latency, duplicate input, disconnection and rejected requests.
- Performance and responsiveness are measured on representative target devices where possible.
- Static/build checks, runtime interaction and visual comparison are distinct evidence categories.

## Acceptance record

For a complex UI change, keep this concise:

```text
Goal / user journey:
Platform / devices / inputs:
Screens and states in scope:
Design tokens/components reused or added:
Observable acceptance checks:
Critical gates: PASS / FAIL / NOT TESTED / N/A (+ evidence)
Runtime tested on:
Risks, trade-offs and follow-ups:
```

An optional 0–3 craft score per applicable checklist area can help compare iterations, but **no aggregate number overrides a failed critical gate**. “Looks polished” and “works correctly” must be assessed separately.
