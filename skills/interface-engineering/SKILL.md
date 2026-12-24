---
name: interface-engineering
description: Design, implement, review, and refine professional interfaces with clear hierarchy, cohesive visual systems, responsive layouts, accessible interaction, and runtime verification. Use for UI/UX tasks on any platform; especially Roblox Studio/Luau, but also web, desktop, and mobile.
---

# SENSE Interface Engineering

Create **usable, deliberate, polished interfaces** that work in the target product and input environment. Good appearance is necessary but not sufficient: behavior, readability, accessibility, performance, and implementation quality are part of the deliverable. This skill is platform-neutral; load only the applicable platform guide.

## Activation

Use when asked to create, redesign, implement, audit, or polish an interface, HUD, menu, dashboard, form, inventory, onboarding flow, or design system. Do **not** activate for backend-only work, generic code cleanup, or purely visual assets without an interface requirement.

## Workflow

1. **Establish the task.** Identify users, primary action, platform, viewport/device classes, input methods, existing design language, and constraints. If a repository exists, inspect only relevant screens, component boundaries, assets and styling. Preserve existing behavior unless explicitly changing it.
2. **Write a concise interface contract.** State the purpose, primary user journey, screen states, navigation, required content, breakpoints/safe areas, success checks, and any accessibility or performance targets. Resolve only blocking ambiguity; otherwise use reversible defaults.
3. **Plan hierarchy before decoration.** Prioritize one clear primary action, meaningful grouping, readable labels and content density. Map navigation and interaction flow. For complex tasks, sketch a wireframe or describe screen regions before code.
4. **Define or reuse design tokens.** Use a coherent scale for typography, spacing, color roles, radii, borders, elevation and motion; support the product identity and contrast. Reuse project components and tokens before adding new ones. Never impose a trendy aesthetic regardless of context.
5. **Implement real behavior.** Make actual interactive controls with keyboard/focus and relevant platform input support. Define loading, empty, success, error, disabled, offline/latency, and permission-denied states where applicable. Avoid fake buttons, dead-end screens, and placeholder features presented as real.
6. **Adapt to the platform.** For Roblox load [Roblox/Luau guide](references/ROBLOX.md); for browser/mobile/desktop load [cross-platform guide](references/CROSS-PLATFORM.md). Keep platform-specific code out of the universal contract.
7. **Review in context.** Use the [quality checklist](references/QUALITY.md) for a proportional review. Test at representative viewport sizes, input methods, and content extremes. Capture runtime evidence where available; static inspection cannot prove interactive behavior.
8. **Ship a scoped result.** Report changed files/screens, real behavior, verification performed, unresolved usability issues, and one prioritized list of future improvements. Do not hold a validated release hostage to speculative redesigns.

## Interaction contract

- Every visible action must have an intentional effect, valid navigation, or a genuinely disabled state with an explanation.
- Never rely on color alone for important status. Give errors actionable copy and success observable feedback.
- Protect destructive actions with appropriate confirmation/undo; show progress for non-instant operations; avoid accidental repeat submissions.
- Support focus order, legible text, adequate hit targets, and platform-relevant assistive input. Apply published accessibility standards when applicable and verify rather than claim compliance.
- Preserve user input where safe across validation failures; represent long, short, translated, missing, and dynamic content.
- Distinguish client presentation from authoritative data and permissions. Interface code is not a security boundary.

## Design decisions

- Prefer intentional alignment and whitespace over decorative noise. One consistent visual language beats unrelated effects and fonts.
- Choose transitions that communicate state; respect reduced-motion preferences when the platform exposes them. Avoid animation that delays core actions.
- Match information density to the task: game HUDs should be glanceable; work dashboards can be information-rich; forms should reduce uncertainty.
- Optimize for maintainability: reusable components when repeated, straightforward local implementation when not. Avoid building a design framework for one screen.
- For an existing product, improve the weakest observable UX issue first; compare before/after against the same acceptance criteria.

## Deliverable and verification

Use the [interface acceptance record](references/QUALITY.md#acceptance-record) for complex screens. Report separately:
- **Implemented:** screens, components, interaction paths and responsive behavior.
- **Checked:** design review, static/lint/build, automated interaction tests, manual runtime tests, devices/viewports tested.
- **Not verified:** anything not actually run or observed; do not claim “AAA”, “pixel-perfect”, WCAG compliance or production-ready on appearance alone.
- **Deferred:** noncritical polish and future enhancements with a clear reason.

If the request is purely conceptual, produce a concrete design specification rather than pretending code or an interactive interface exists.

## P0 execution capabilities (native SENSE tools)

The four capabilities below are **executable Python utilities**, not merely aspirational agent instructions. Invoke from the SENSE repository root with `python -m sense_interface`. Use the complete [operator guide](../../docs/INTERFACE-ENGINEERING.md) and the [Studs Simulator example](../../examples/interface/studs-simulator.json) when needed. Optional Pillow is required only for screenshot analysis/comparison.

### 1. Visual Intelligence — measure, then interpret

- Run `python -m sense_interface analyze screenshot.png` to collect dimensions, approximate dominant colors, brightness, saturation proxy and a 3x3 spatial-detail map.
- Combine these metrics with direct visual inspection and reference requirements to identify hierarchy, contrast, crowding, viewport risk and design intent. The tool's pixel metrics alone **cannot** identify buttons or determine whether a screenshot is aesthetically good.
- For design tokens, use `contrast_ratio()` and review actual compositing before describing accessible contrast.
- Do not invent reference details, semantic classifications or screenshot observations not present in evidence.

### 2. Intelligent Layout — prioritize gameplay and interactions

- Define a compact JSON interface specification: component IDs, labels, kinds, priority, regions, dimensions, optional/compact behavior, and central gameplay exclusion areas where applicable.
- Run `python -m sense_interface layout examples/interface/studs-simulator.json --viewport 1280x720` and repeat at `390x844`.
- Inspect placed bounds, protected-zone clearance, collisions and `required_unplaced`. **Never silently hide a required control** to make a layout fit.
- On mobile, hide only explicitly optional elements; preserve core controls and essential feedback.
- Treat placement as a starting point requiring visual/runtime refinement, not an automatic guarantee of good UI.

### 3. Component Engineering — generate real, testable structures

- Run `python -m sense_interface build examples/interface/studs-simulator.json --out dist/studs-ui`.
- Outputs: responsive `index.html`, authored Roblox `SENSE_UI.rbxmx` (`ScreenGui` with named descendants), `layout.json`, and `manifest.json` for unplaced items, warnings and scope.
- The generated Roblox UI is imported into `StarterGui` in Studio. The generator **does not** build production UI instances with `Instance.new()`. It uses authored instances plus a LocalScript for screen breakpoint switching and only `toggle`, `show`, `hide` panel actions.
- Undefined game actions are **non-interactive placeholders**; connect real game logic explicitly in the project and validate server authority. Do not claim purchases, teleport, inventory or other actions work until integrated.
- This is a constrained UI compiler for structured specs. It does not automatically convert arbitrary mockup pixels into equivalent visual components.

### 4. Visual Verification — compare actual screenshots

- Capture the implementation in a real browser or Roblox Studio, with the same viewport and reproducible UI state as the reference.
- Run `python -m sense_interface compare approved.png implemented.png --tolerance 18 --diff dist/interface-diff.png --max-changed 0.05`.
- The comparator measures changed-pixel fraction and average channel differences. Accept controlled `--ignore x,y,w,h` regions only for known dynamic content, recording why they were excluded.
- A small diff is **not** proof of usability, functional correctness or pixel-perfect reproduction under different device settings. A large diff may reflect intentionally different content. Review the image, layout and interaction tests separately.

### P0 completion gates

- Confirm the required viewports have no `required_unplaced`, and essential actions remain discoverable.
- Review input and visible state transitions on each target platform; `ScreenGui` XML parse alone is not Roblox Studio playtesting.
- Record exact commands, screenshots, test evidence and unverified claims.
- Stop expanding the scope once the agreed interface criteria pass. Keep noncritical polish in a versioned follow-up.

## UI Migration — preserve functional Roblox interfaces

Use **SENSE UI Migration** when a user already has a Lua/Luau UI constructed
with `Instance.new()` and wants authored `ScreenGui` hierarchy while retaining
existing behavior. Do not rebuild from scratch by default.

1. Start with the **original source**, relevant project tree, and an inventory
   of dynamic UI templates and event handlers. Work from a clean git state.
2. Run `python -m sense_interface migrate path/to/LegacyHUD.client.luau --out dist/ui-migration --dry-run`.
   Read the report. If the converter refuses a nested/dynamic pattern, **do not
   bypass the guard or blindly delete the constructor**.
3. Run the command again without `--dry-run` to generate an authored Roblox
   `MigratedGui.rbxmx`, a rewritten `MigratedUIController.client.luau`,
   and `migration-report.json`.
4. Import the `.rbxmx` into Roblox Studio. Place its `ScreenGui` in
   `StarterGui`. The imported model already embeds the generated
   `MigratedUIController` LocalScript; **do not install a second copy**
   of the sidecar controller unless intentionally using it instead.
5. Inspect `WaitForChild` bindings and runtime property fallbacks. Preserve
   events, remote interactions, dynamic state changes and server authority.
   Dynamic lists should generally clone pre-authored templates. More complex
   scripts require a manual staged migration; the tool intentionally refuses
   unsafe static conversion.
6. Compare screenshots and actual behavior before/after in Studio on
   desktop/mobile/gamepad where supported. Test respawn and double-binding,
   latency and multiplayer behavior. Never infer equivalence from XML parsing.
7. Leave the original script untouched until the replacement passes tests;
   remove the old script only after an explicit cutover to avoid duplicated HUDs.

See [UI Migration Guide](../../docs/UI-MIGRATION.md). This migration is a
conservative subset converter, **not a complete Luau parser or proof of
behavioral equivalence**. It never edits the source script or overwrites
previously generated artifacts by default.

## Roblox banking reference

