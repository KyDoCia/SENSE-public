# SENSE Interface Engineering — Web, Mobile and Desktop

Load this when the target isn't Roblox. Use the target's **existing component system and design tokens** before creating new dependencies.

## Browser and web application

- Use semantic controls (`button`, `a`, `label`, form elements), keyboard operability, visible focus and accessible names. Do not substitute clickable generic containers for semantic actions without reason.
- Establish responsive layout behavior for compact, medium and wide screens based on actual content breakpoints; avoid horizontal overflow and hidden primary actions.
- Test real states: loading, skeleton where useful, empty, validation error, offline/retry, permission denied and successful submission.
- Follow applicable WCAG 2.2 criteria and use browser/devtools and assistive technology checks where available. Do not assert WCAG conformance without appropriate audit.
- Ensure dynamic status updates are understandable for assistive tech where supported (e.g. relevant live regions); retain focus predictably through dialogs and navigation.
- Check Core Web Vitals or relevant performance telemetry only when measured; avoid excessive animation and layout shifts.

## Mobile and desktop apps

- Follow native platform conventions for navigation, safe areas, gestures, touch targets, keyboard shortcuts and system dialogs.
- Account for screen readers, large text, font scaling, reduced motion, high-contrast settings and locale changes.
- Make background/offline state, permission prompts, resuming from suspension and network failure visible and recoverable when relevant.
- Test compact and expanded windows, keyboard-only use, and the platform's supported input methods.

## Shared guidance

- Prefer native controls for accessibility and predictable behavior, then apply consistent visual style.
- Keep state transitions deterministic and reversible where possible.
- Avoid fake data or misleading loading/completion indicators.
- Use image/media assets with legitimate usage rights; optimize loading sizes and fallbacks.
- Verify on actual runtime and representative devices before claiming shipping readiness.
