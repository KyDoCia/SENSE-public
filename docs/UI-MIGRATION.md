# SENSE UI Migration — Instance.new to authored ScreenGui

**Purpose:** migrate the static visual portion of an existing Roblox Lua/Luau UI into real, editable instances, **without replacing or reinventing the logic**.

This is a conservative tool for a restricted, statically declared builder subset, **not** an unrestricted Luau-to-Roblox compiler. The converter refuses ambiguous migration and never rewrites the original script.

## Quick start (Python 3.10+, no external dependencies)

From the SENSE repository root:

```powershell
python -m sense_interface migrate examples/interface/migration/legacy-hud.client.luau --out dist/legacy-hud --dry-run
python -m sense_interface migrate examples/interface/migration/legacy-hud.client.luau --out dist/legacy-hud
```

An installation of Roblox Studio is **not** needed to generate the candidate assets, but **is required to import and validate them in actual play mode**.

The command produces:

- `MigratedGui.rbxmx`: real Roblox instance tree rooted in a `ScreenGui`, containing a migrated `LocalScript`.
- `MigratedUIController.client.luau`: identical generated controller as a sidecar for diff/review or source-controlled replacement. **Do not run both copies simultaneously.**
- `migration-report.json`: root name, converted node/property counts, untouched runtime fallbacks, removed static setup lines, warnings and mandatory runtime checks.

The original script is never edited; the tool refuses to overwrite existing output artifacts. `--dry-run` never creates the output directory.

## Supported automated migration

A single top-level block of statements using:

```luau
local hud = Instance.new("ScreenGui")
hud.Name = "Hud"
hud.Parent = playerGui
local action = Instance.new("TextButton")
action.Name = "Action"
action.Parent = hud
action.Size = UDim2.fromOffset(180, 52)
action.Text = "Press"

action.Activated:Connect(function()
    print("Click logic preserved")
end)
```

The migrated UI is authored in the `.rbxmx` hierarchy. Instead of creating the widgets at runtime, the controller binds pre-authored instances:

```luau
local hud = script.Parent
local action = hud:WaitForChild("Action")

action.Activated:Connect(function()
    print("Click logic preserved")
end)
```

The tool recognizes one `ScreenGui`, top-level statically declared supported UI classes, unique child names, parents assigned to other migrated variables, and literal static properties such as `Text`, `Size`, `Position`, `Color3`, `UDim`, `Vector2`, simple booleans and numbers. Unsupported styling expressions (e.g. `Enum.Font.GothamBold`, computed values) stay in the controller **at runtime**, not lost.

## What is intentionally refused

- Constructors under loops, branches, functions, asynchronous callbacks, or computed class expressions.
- Dynamic parents, reparenting, multiple roots, duplicate sibling names, cycles and ambiguous bindings.
- Arbitrary executable statements interleaved before all GUI constructors are declared.
- Original uses of `script.Parent` or other `script.` / `script:` accesses, because moving the LocalScript into ScreenGui changes their meaning.
- Scripts with multiple GUI trees or source-dependent building behavior.
- Any migration whose safety cannot be established by the limited source analysis.

Not every method or syntax feature of Luau is parsed. Lua long strings/comments and quoted string literals are ignored during constructor discovery. The converter explicitly fails closed for unsupported GUI creation. For advanced logic, **manually refactor the UI in stages**: preserve controllers, author static templates, bind to them, and use `:Clone()` for genuinely dynamic rows/cards/notifications.

## Roblox Studio cutover

1. Commit or back up your project. Record the original interface in Play mode, including desktop and mobile screenshots.
2. Run `migrate ... --dry-run` and inspect the report. If refused, do **not** force it through by deleting builders; use manual migration.
3. Generate to a new empty folder and review the Lua sidecar and generated instance tree.
4. In **Roblox Studio**, import `MigratedGui.rbxmx` and place the resulting `ScreenGui` in `StarterGui`.
5. Ensure only one controller runs: the `.rbxmx` already embeds a LocalScript. The separate `.client.luau` file is a reference copy.
6. In an isolated test place, disable the old builder **only after** comparing GUI instance tree, visual states, events and runtime output. Do not run the old script and migrated ScreenGui together in production.
7. Test Play, respawn, mobile viewport, gamepad (where applicable), remote validation, latency and dynamic content. Compare screenshots with `python -m sense_interface compare` where useful.
8. Commit after tests. If any behavior differs, restore the original script and investigate the migration report.

## Safety and compatibility boundaries

- Static source-to-XML transformation is **not proof of runtime behavioral equivalence**.
- The parser is intentionally restricted and rejects many ordinary real-world builders requiring manual treatment.
- Some properties remain runtime assignments to preserve expressions, which means not all style values are immediately visible as editable Studio properties.
- Runtime-created dynamic items require independent template and state migration.
- GUI import, Studio syntax/runtime, security and user-input behavior have not been verified by Python tests alone.
- The tool does **not** intercept tools, edit the original project, invoke Studio or alter project settings.

See [Interface Engineering](INTERFACE-ENGINEERING.md) and the [Roblox guide](../skills/interface-engineering/references/ROBLOX.md).
