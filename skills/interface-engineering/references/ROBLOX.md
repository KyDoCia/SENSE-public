# SENSE Interface Engineering — Roblox Studio / Luau

Load this guide only for Roblox UI work. The universal [skill workflow](../SKILL.md) still applies.

## Interface architecture

- Prefer **real authored `ScreenGui` instances in `StarterGui`**, built and arranged in Studio or the project's synced asset workflow. Keep controller logic in LocalScripts/modules. Do not generate an entire production interface with `Instance.new()` by default.
- For repeated runtime content (inventory cards, player rows, notifications), clone pre-authored, named UI templates, populate their data, and clean them up on removal. Ask before changing a project convention that explicitly forbids runtime instance creation.
- Use clear hierarchy and boundaries: `ScreenGui` > screen/view containers > reusable components > authored templates. Separate UI rendering/state from remote calls and game rules.
- Use `PlayerGui` runtime copies carefully: account for respawns, `ResetOnSpawn`, duplicate connections, initialization ordering, and destroyed references.
- Only add infrastructure when real UI complexity justifies it; a small menu need not become a framework.

## Layout and look

- Build for different aspect ratios (desktop, tablet, phone), resolution scales, screen insets/safe areas, and the Roblox top bar.
- Prefer thoughtful `Scale`/`Offset` combinations, `AnchorPoint`, `UIListLayout`, `UIPadding`, `UISizeConstraint`, `UIAspectRatioConstraint`, `AutomaticSize` and flexible containers. Verify how combinations behave, especially `AutomaticSize` with scaled descendants.
- Use a controlled text-size strategy (`UITextSizeConstraint` where useful). Do not depend on unconstrained `TextScaled` as a universal fix.
- Keep contrast, layering (`ZIndex`), overlays and scroll behavior predictable; ensure text and hit targets remain readable on small screens.
- Favor style tokens for typography, spacing, colors, transitions and state colors. Avoid overuse of gradients, strokes, shadows and blur.

## Input and feedback

- Support mouse, touch and gamepad according to the game's target devices. Review `GuiService` selection/focus behavior, `Selectable` controls, navigation order and input conflicts.
- Buttons should give prompt feedback through `Activated` or the appropriate platform event. Provide visible focus/pressed/disabled states.
- Verify opening/closing flow, modal focus, escape/back actions, multiplayer state changes, high-latency feedback and rapid repeated input.
- Animate through `TweenService` when appropriate; do not tween the same property from multiple competing controllers. Respect runtime performance.

## Networking and trust

- Keep game-changing outcomes server-authoritative. The client may request a purchase, transfer, inventory action or equip action but must not determine its own permissions, balances or rewards.
- Validate RemoteEvent/RemoteFunction payloads, game state, distance/ownership if relevant, and rate limits on the **server**. UI disabled states are only usability, never enforcement.
- Never claim a cosmetic HUD or local state check is an anti-cheat/security control.

## Tests and handoff

1. Inspect exact `StarterGui` hierarchy, linked scripts, conventions and existing tokens/assets before edits.
2. Verify desktop windowed and wide views, at least one small mobile viewport, and gamepad selection if the game supports it.
3. Test UI in **Roblox Studio Play/Start Server with clients** for state changes, lifecycle, replication, rejection and latency where possible.
4. Run `rojo build`, StyLua, Selene and Luau tests if configured; record actual commands and results. None replaces Studio interaction validation.
5. If Studio is unavailable, mark responsiveness, gameplay feedback and runtime behavior **NOT VERIFIED**. Do not label an interface “smooth”, “bug-free” or “AAA” from source alone.

## Recommended first-pass checks

HUD: glanceability, obstruction of crosshair/gameplay, dynamic numeric content, safe edges, fade/visibility lifecycle.

Menus: selected item visibility, cancel/back, focus recovery, modal layering, controller support, loading and empty states.

Inventory/shop: item counts, long names, scrolling, duplicate purchases, server rejection and stale balance updates.

Notifications: priority, truncation, dismissal, stacking, timing and nonblocking placement.


## Migration of existing scripted UIs

For interfaces currently built at runtime with `Instance.new()`, prefer
the **UI Migration** procedure in [the skill](../SKILL.md) over wholesale
rewrites. Start by classifying static hierarchy/properties versus dynamic
templates, effects, lifecycle, controller state, and network interactions.
Run the SENSE converter in dry-run mode first. It supports only simple
top-level, statically parented `ScreenGui` trees and preserves event code
as Luau; unsupported dynamic builders need explicit manual migration.
Never ship both the original builder and the replacement simultaneously.
