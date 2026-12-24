# SENSE Interface Engineering — P0 Operator Guide

SENSE Interface Engineering is a cross-platform UI **design-and-implementation workflow** with four native Python tools: screenshot measurement, constrained layout planning, component generation, and pixel regression comparison. Roblox is a prioritized integration target, not a mandatory dependency.

The skill remains at [`skills/interface-engineering/SKILL.md`](../skills/interface-engineering/SKILL.md). Its platform-specific guidance remains in [Roblox](../skills/interface-engineering/references/ROBLOX.md), [Cross-Platform](../skills/interface-engineering/references/CROSS-PLATFORM.md), and [Quality](../skills/interface-engineering/references/QUALITY.md).

## Run locally (Python 3.10+)

Only screenshot analysis/visual verification require **Pillow**:

```powershell
python -m pip install "Pillow>=10,<13"
python -m sense_interface doctor
python -m sense_interface analyze reference.png
python -m sense_interface layout examples/interface/studs-simulator.json --viewport 1280x720
python -m sense_interface layout examples/interface/studs-simulator.json --viewport 390x844
python -m sense_interface build examples/interface/studs-simulator.json --out dist/studs-ui
python -m sense_interface compare reference.png screenshot.png --tolerance 18 --diff dist/diff.png --max-changed 0.05
python -m unittest discover -s tests -v
```

These commands do not change global agent configuration or install Codex/Claude. Without Pillow, layout/build/doctor and standard-library-only checks still work; screenshot functions provide a clear dependency error. Installation on the user's Windows machine is **deferred**.

## 1. Visual Intelligence

`analyze` computes approximate 6-color palette, brightness, saturation proxy, overall dimensions, and spatial-detail density across nine image zones. `contrast_ratio()` measures token contrast (opaque colors only).

**It does not perform semantic image recognition, OCR, UI segmentation or aesthetic scoring.** An agent may visually inspect an uploaded screenshot where a vision-capable environment is provided, but must distinguish its observations from numeric tool output. Game scenery contributes to the same image metrics as the HUD.

Recommended process: collect one approved screenshot, record explicit visual intent and zones, analyze image statistics, then write the target layout spec.

## 2. Intelligent Layout

JSON schema sketch:

```json
{
  "name": "My HUD",
  "theme": {"surface": "#14213B", "text": "#FFFFFF", "accent": "#38BDF8"},
  "safe_margin": 16,
  "gap": 10,
  "compact_breakpoint": 700,
  "protected_areas": [{"x": 0.35, "y": 0.30, "width": 0.30, "height": 0.40}],
  "components": [
    {"id": "coins", "kind": "stat", "label": "Coins 100", "region": "top-left", "width": 165, "height": 55, "priority": 10},
    {"id": "shop", "kind": "button", "label": "Shop", "region": "top-right", "width": 90, "height": 55,
     "action": {"type": "toggle", "target": "shop-panel"}},
    {"id": "shop-panel", "kind": "panel", "label": "Shop", "region": "center", "layer": "overlay",
     "width": 300, "height": 260, "compact_width": 260, "initially_visible": false}
  ]
}
```

Component kinds: `stat`, `label`, `button`, `panel`, `progress` (progress `value` 0..1).
Regions: `top-left`, `top-center`, `top-right`, `middle-left`, `center`, `middle-right`, `bottom-left`, `bottom-center`, `bottom-right`.

Actions: `toggle`, `show`, `hide` with a real existing target ID; the only executable behavior is **local panel visibility**. Backend/game actions require implementation in the application. Optional controls may declare `optional: true`, `hide_on_compact: true`. Essential controls must remain visible, or the planner reports failure. Compact dimension overrides use `compact_width` and `compact_height`.

A `protected_areas` rectangle is normalized to screen dimensions and reserves gameplay visibility for the HUD. Overlay panels may intentionally cover those areas. Inactive modals may share the same central placement.

The deterministic planner uses prioritized anchor candidates, overlap checks and conservative overflow reporting. It is not a constraint solver or a general automatic responsive layout engine. Always inspect outputs on representative resolutions.

## 3. Component Engineering

`build` generates:

- `index.html`: a self-contained responsive browser screen using semantic buttons and local panel state changes.
- `SENSE_UI.rbxmx`: a **Roblox XML model** with real pre-authored `ScreenGui`, `Frame`, `TextLabel`, `TextButton`, `UICorner`, `UIStroke` and a small `LocalScript`.
- `layout.json`: exact component positions for desktop/compact, reserved areas and overflow reports.
- `manifest.json`: outputs, token contrast, omitted optional items and nonfunctional controls.

To use in Roblox: import `SENSE_UI.rbxmx` in **Roblox Studio**, move its `ScreenGui` into `StarterGui`, inspect its hierarchy, test desktop/mobile breakpoints in Play, and connect project-specific actions using server validation. The UI controller chooses between authored `Desktop`/`Compact` frames using camera viewport size. It does **not** create widgets with `Instance.new()`.

The generated UI is a **functional starting structure**, not an exact recreation of a screenshot, a full simulator game, or a connected purchase/reward interface. Any buttons without supported visibility actions are intentionally non-interactive. Styling currently supports core palette, readable text, rounded panels and outlines. Icons, images, fonts/assets, full panel composition, complex interactions, animation, layout constraints in Studio, and visual design refinement require project-specific work.

## 4. Visual Verification

`compare` requires equal-size screenshots and examines per-pixel RGB differences. It outputs a changed fraction, mean channel error and optional PNG diff map. `--max-changed` sets an explicit regression threshold (exit code 2 if exceeded).

**Limits:** visual regression is sensitive to resolution, lighting, font rasterization, texture animation and frame timing. It cannot decide whether a design is attractive, a button works, an interface is accessible, or a Roblox remote is secure. For real validation, combine the diff with manual visual review, interaction tests and performance checks.

## UI Migration (reuse existing Roblox UI)

Use `python -m sense_interface migrate path/to/LegacyHUD.client.luau --out dist/migrated-hud --dry-run` to inspect a safe migration preview; remove `--dry-run` to generate `.rbxmx`, sidecar Luau controller and report. The old file is never rewritten.

The tool handles a restricted static `Instance.new()` GUI hierarchy, preserving event handlers and dynamic logic while binding to pre-authored instances. It intentionally refuses loops, computed parents, ambiguous hierarchy and source that depends on the old `script.Parent`. Import and test in Roblox Studio before replacing any running builder. See [UI Migration Guide](UI-MIGRATION.md).

## Deliverable gates

1. Reference, user goals and platform limitations understood.
2. Essential items fit all required viewport profiles; protected gameplay area preserved.
3. Generated artifacts parse correctly and supported actions work after runtime testing.
4. Actual screenshot reviewed, with explicit acceptable deviations.
5. Build, unit tests and runtime checks reported separately. Do not claim Studio testing unless Studio was actually run.

## CI status

The repository workflow tests Python 3.10/3.12, validates skill links, builds the example HUD and parses its Roblox XML, and uploads the generated sample. This is **static and automated validation**, not evidence of Roblox Studio runtime behavior.

## Scope guard

No visual editor, image-to-Roblox auto conversion, multi-agent designer, vast theme library, or unbounded component framework is required for P0. Future improvements should be driven by observed gaps while building and evaluating actual interfaces.
