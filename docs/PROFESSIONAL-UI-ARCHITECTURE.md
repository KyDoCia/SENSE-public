# SENSE Interface Engineering — Professional UI Architecture

This document records a **bounded implementation plan** for reusable, visually consistent interfaces. SENSE stays platform-neutral: Roblox support is an optional integration and never defines the universal runtime.

## Scope

The public toolkit includes an authored UI generator and a conservative static GUI migration tool. Domain-specific application services are not included.

## Layer contracts

| Layer | Purpose | Where it lives |
| --- | --- | --- |
| Design specification | Visual hierarchy, tokens, typography, states and responsive rules | Domain spec + Studio authoring builder |
| Authored views | `ScreenGui`, panels, buttons, forms, templates; editable in Studio | Generated XML model `.rbxmx` |
| UI controller | Navigation, ephemeral forms, loading/empty/error states, cloned rows, focus and responsive view | `LocalScript` |
| Domain adapter | Transform server-verified snapshots to a view model; never write balances in UI | Domain controller and shared protocol |
| Domain service | Authorization, amount bounds, operations, idempotency and accounting | Server-only ModuleScripts |
| Integration boundary | Connect existing persistence, factions, dealerships and other game services without replacing them | Explicit production adapters |
| Verification | Static tests + Rojo + screenshots + actual Studio gameplay tests | CI artifacts + manual runtime evidence |

### Foundational interface rules

- New permanent visual components are authored once and imported, not created with `Instance.new()` every session.
- Dynamic UI uses pre-authored templates cloned at runtime with bounded lists, cleanup and deterministic order.
- Each feature owns a view controller; global navigation state is introduced only when multiple real systems need it.
- Client-facing remotes do not control balances, inventories, purchase rights or permissions.
- UI reports genuine pending/success/error states and never reports success before a server response.
- Every major page has an explicit small-screen design; shrinking a desktop window without reflow is not accepted.
- Visual acceptance requires actual Studio screenshots in desktop and mobile viewports. XML and CI cannot make subjective quality claims.
- No hidden application dependencies: importing a model without its required server modules must fail visibly and safely.

## Component categories for reuse

Proposed reusable component categories include:

- Typography scale: kicker, section title, data figure, caption.
- Surface types: app window, sidebar, hero balance, financial card, dialog, notice.
- Controls: button, text input, tabs, confirmation.
- Data rendering: scrolling list and authored transaction-row template.
- Motion/responsiveness: viewport-based desktop/mobile variant switching, no per-frame update loop.
- Theme: independent palette shared through the offline authoring layer.

Other systems should adopt these foundations while preserving their own domain presentation and interaction needs.

## Next systems — contract before copying

| System | Primary reusable pieces | Domain concerns |
| --- | --- | --- |
| Concessionária | Tabs, preview panel, item list, purchase confirmation | Vehicle ownership, spawn rules, pricing authority |
| Loja de roupas | Catalog grid, filters, preview, fitting controls | Avatar items, ownership, purchase/equip |
| Celular | Navigation stack, device frame, virtualized list, notifications | Multiple apps, messaging, server state |
| Painel de facção/corporação | Role-aware panels, member rows, action confirmations | Permissions, ranks, logs |
| Pack policial | Stateful controls, evidence lists, map overlays | Server authorization and anti-abuse |
| Rádio | Channels, push-to-talk status, device shortcuts | Permission, audio channels, UI input conflicts |

These are **planned integrations**, not existing functional SENSE apps.

## Definition of completion

For each feature:

1. Studio asset builds via Rojo, and all structural/unit checks pass.
2. Real client-server behavior tested with at least two Studio players where multiplayer matters.
3. Nonhappy paths tested (missing data, invalid inputs, rapid clicks, disconnects, unauthorized access).
4. Desktop/mobile screenshots reviewed for alignment, legibility, hierarchy and interaction affordances.
5. Production service adapters installed, tested and safe persistence confirmed where needed.
6. Only then claim the system is functional and ready for delivery.

The toolkit demonstrates static authoring and migration only. Studio runtime/visual acceptance and production-specific integration remain necessary.
