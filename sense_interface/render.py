"""SENSE Interface Engineering: real HTML and Roblox Studio GUI artifacts.

The generated Roblox XML contains authored ScreenGui/Frames/TextButtons/LocalScript,
not runtime GUI construction via Instance.new(). Only local visibility actions are
wired; external game actions deliberately remain disabled until integrated.
"""
from __future__ import annotations

from html import escape
from pathlib import Path
import json
import xml.etree.ElementTree as ET

from .layout import plan_layout, validate_spec
from .visual import contrast_ratio


def _colors(spec):
    theme = spec.get("theme", {})
    return {name: theme.get(name, default) for name, default in
            (("surface", "#14213b"), ("text", "#ffffff"), ("accent", "#38bdf8"))}


def _hex_rgb(code):
    return tuple(int(code[pos:pos+2], 16) / 255 for pos in (1, 3, 5))


def _rect_css(item, viewport):
    width, height = viewport["width"], viewport["height"]
    return (f"left:{100*item['x']/width:.5f}%;top:{100*item['y']/height:.5f}%;"
            f"width:{100*item['width']/width:.5f}%;height:{100*item['height']/height:.5f}%")


def _html_view(layout, variant):
    parts = [f'<div class="sense-view sense-{variant}" data-view="{variant}">']
    ids = {item["id"] for item in layout["components"]}
    warnings = []
    for item in layout["components"]:
        item_id = escape(variant + "-" + item["id"], quote=True)
        label = escape(item["label"])
        kind = item["kind"]
        classes = f"ui-item ui-{kind}"
        style = escape(_rect_css(item, layout["viewport"]), quote=True)
        hidden = " hidden" if not item["initially_visible"] else ""
        action = item.get("action")
        if kind == "button" and action and action["target"] in ids:
            target = escape(variant + "-" + action["target"], quote=True)
            parts.append(f'<button type="button" id="{item_id}" class="{classes}" '
                         f'style="{style}" data-action="{escape(action["type"])}" '
                         f'data-target="{target}"{hidden}>{label}</button>')
        elif kind == "button":
            warnings.append(f"{variant}:{item['id']} has no supported local action; disabled")
            parts.append(f'<button type="button" id="{item_id}" class="{classes}" '
                         f'style="{style}" disabled{hidden}>{label}</button>')
        elif kind == "progress":
            value = item.get("value", 0)
            percent = max(0, min(100, round(float(value)*100)))
            parts.append(f'<div id="{item_id}" class="{classes}" style="{style}" '
                         f'role="progressbar" aria-label="{escape(item["label"], quote=True)}" '
                         f'aria-valuemin="0" aria-valuemax="100" aria-valuenow="{percent}"{hidden}>'
                         f'<span class="ui-progress-fill" style="width:{percent}%"></span>'
                         f'<span class="ui-progress-label">{label}</span></div>')
        else:
            parts.append(f'<div id="{item_id}" class="{classes}" style="{style}"{hidden}>{label}</div>')
    parts.append("</div>")
    return "\n".join(parts), warnings


def _html(spec, desktop, compact):
    colors = _colors(spec)
    big, warnings1 = _html_view(desktop, "desktop")
    small, warnings2 = _html_view(compact, "compact")
    title = escape(spec["name"])
    code = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — SENSE UI</title>
<style>
:root {{ --surface:{colors['surface']}; --text:{colors['text']}; --accent:{colors['accent']}; }}
* {{ box-sizing:border-box; }}
html,body {{ margin:0; width:100%; height:100%; background:#08101d; color:var(--text);
             font-family:system-ui,Arial,sans-serif; }}
.sense-stage {{ position:relative; width:100vw; height:100dvh; overflow:hidden; }}
.sense-view {{ position:absolute; inset:0; }}
.sense-compact {{ display:none; }}
.ui-item {{ position:absolute; display:flex; align-items:center; justify-content:center;
            min-width:0; overflow:hidden; padding:0.4em 0.65em; text-align:center;
            border-radius:12px; border:1px solid #ffffff33; background:var(--surface);
            color:var(--text); font-size:clamp(12px,1.35vw,19px); font-weight:650;
            box-shadow:0 4px 12px #0006; text-overflow:ellipsis; }}
.ui-button {{ font:inherit; font-weight:700; cursor:pointer; border-color:var(--accent); }}
.ui-button:hover:not(:disabled),.ui-button:focus-visible {{
  outline:2px solid var(--accent); outline-offset:2px; filter:brightness(1.14);
}}
.ui-button:active:not(:disabled) {{ transform:scale(.98); }}
.ui-button:disabled {{ cursor:not-allowed; opacity:.5; }}
.ui-label {{ background:transparent; border:0; box-shadow:none; }}
.ui-panel {{ border-color:var(--accent); }}
.ui-progress {{ background:#14213b; justify-content:flex-start; padding:0; }}
.ui-progress-fill {{ position:absolute; left:0; top:0; bottom:0; background:var(--accent); }}
.ui-progress-label {{ position:relative; z-index:1; text-shadow:0 1px 2px #000; }}
[hidden] {{ display:none !important; }}
@media(max-width:699px) {{
  .sense-desktop {{ display:none; }} .sense-compact {{ display:block; }}
  .ui-item {{ font-size:clamp(12px,3.2vw,17px); }}
}}
</style></head><body><main class="sense-stage" aria-label="{title}">
{big}
{small}
</main>
<script>
document.querySelectorAll('[data-action]').forEach((button) => {{
  button.addEventListener('click', () => {{
    const target = document.getElementById(button.dataset.target);
    if (!target) return;
    if (button.dataset.action === 'toggle') target.hidden = !target.hidden;
    if (button.dataset.action === 'show') target.hidden = false;
    if (button.dataset.action === 'hide') target.hidden = true;
  }});
}});
</script></body></html>
"""
    return code, warnings1 + warnings2


def _property(properties, tag, name, value):
    element = ET.SubElement(properties, tag, {"name": name})
    element.text = str(value)
    return element


def _udim2(props, name, x_scale, x_offset, y_scale, y_offset):
    obj = ET.SubElement(props, "UDim2", {"name": name})
    for tag, value in (("XS", x_scale), ("XO", x_offset), ("YS", y_scale), ("YO", y_offset)):
        ET.SubElement(obj, tag).text = str(value)


def _color(props, name, code):
    element = ET.SubElement(props, "Color3", {"name": name})
    for tag, value in zip("RGB", _hex_rgb(code)):
        ET.SubElement(element, tag).text = f"{value:.7f}"


class _Xml:
    def __init__(self):
        self.counter = 0

    def item(self, parent, kind, name):
        self.counter += 1
        element = ET.SubElement(parent, "Item",
                                {"class": kind, "referent": f"RBX{self.counter}"})
        props = ET.SubElement(element, "Properties")
        _property(props, "string", "Name", name)
        return element, props

    def rounded(self, parent, color):
        _, props = self.item(parent, "UICorner", "RoundedCorners")
        dim = ET.SubElement(props, "UDim", {"name": "CornerRadius"})
        ET.SubElement(dim, "S").text = "0"
        ET.SubElement(dim, "O").text = "12"
        _, stroke = self.item(parent, "UIStroke", "Outline")
        _color(stroke, "Color", color)
        _property(stroke, "float", "Thickness", "1.5")


def _roblox_view(builder, gui, layout, variant, colors):
    root, props = builder.item(gui, "Frame", variant)
    _udim2(props, "Size", 1, 0, 1, 0)
    _udim2(props, "Position", 0, 0, 0, 0)
    _property(props, "float", "BackgroundTransparency", "1")
    _property(props, "bool", "Visible", "true" if variant == "Desktop" else "false")
    vw, vh = layout["viewport"]["width"], layout["viewport"]["height"]
    ids = {item["id"] for item in layout["components"]}
    actions = []
    warnings = []
    for item in layout["components"]:
        action = item.get("action")
        wired = (item["kind"] == "button" and action and action["target"] in ids)
        kind = "TextButton" if wired else ("Frame" if item["kind"] == "progress" else "TextLabel")
        instance, p = builder.item(root, kind, item["id"])
        _udim2(p, "Position", item["x"]/vw, 0, item["y"]/vh, 0)
        _udim2(p, "Size", item["width"]/vw, 0, item["height"]/vh, 0)
        _property(p, "float", "BackgroundTransparency", "1" if item["kind"] == "label" else "0.08")
        _color(p, "BackgroundColor3", colors["surface"])
        _property(p, "int", "BorderSizePixel", "0")
        _property(p, "bool", "Visible", "true" if item["initially_visible"] else "false")
        if kind in ("TextLabel", "TextButton"):
            _property(p, "string", "Text", item["label"])
            _property(p, "float", "TextSize", "17" if variant == "Compact" else "19")
            _color(p, "TextColor3", colors["text"])
            _property(p, "bool", "TextWrapped", "true")
            _property(p, "token", "Font", "4")  # SourceSansBold
        if item["kind"] != "label":
            builder.rounded(instance, colors["accent"])
        if item["kind"] == "progress":
            value = max(0, min(1, float(item.get("value", 0))))
            fill, fp = builder.item(instance, "Frame", "Fill")
            _udim2(fp, "Size", value, 0, 1, 0)
            _udim2(fp, "Position", 0, 0, 0, 0)
            _color(fp, "BackgroundColor3", colors["accent"])
            _property(fp, "int", "BorderSizePixel", "0")
            title, tp = builder.item(instance, "TextLabel", "ProgressLabel")
            _udim2(tp, "Size", 1, 0, 1, 0)
            _property(tp, "float", "BackgroundTransparency", "1")
            _property(tp, "string", "Text", item["label"])
            _color(tp, "TextColor3", colors["text"])
            _property(tp, "float", "TextSize", "17" if variant == "Compact" else "19")
            _property(tp, "bool", "TextWrapped", "true")
            _property(tp, "token", "Font", "4")
        if item["kind"] == "button":
            if wired:
                actions.append((item["id"], action["target"], action["type"]))
            else:
                warnings.append(f"{variant}:{item['id']} has no supported local action; rendered non-interactive")
    return actions, warnings


def _roblox(spec, desktop, compact):
    colors = _colors(spec)
    builder = _Xml()
    root = ET.Element("roblox", {"version": "4"})
    ET.SubElement(root, "External").text = "null"
    ET.SubElement(root, "External").text = "nil"
    gui, props = builder.item(root, "ScreenGui", "SENSE_UI")
    _property(props, "bool", "ResetOnSpawn", "false")
    _property(props, "bool", "IgnoreGuiInset", "false")
    _property(props, "bool", "Enabled", "true")
    large_actions, warnings1 = _roblox_view(builder, gui, desktop, "Desktop", colors)
    small_actions, warnings2 = _roblox_view(builder, gui, compact, "Compact", colors)
    script, sp = builder.item(gui, "LocalScript", "SenseInterfaceController")
    lines = [
        "-- SENSE generated: responsive switching and local panel visibility only.",
        "-- This controller never grants purchases, rewards, or other server authority.",
        "local gui = script.Parent",
        "local desktop = gui:WaitForChild('Desktop')",
        "local compact = gui:WaitForChild('Compact')",
        f"local breakpoint = {int(spec.get('compact_breakpoint', 700))}",
        "local function updateViewport()",
        "    local camera = workspace.CurrentCamera",
        "    if not camera then return end",
        "    local small = camera.ViewportSize.X < breakpoint",
        "    desktop.Visible = not small",
        "    compact.Visible = small",
        "end",
        "for _, view in ipairs({desktop, compact}) do",
        "    local bindings = {}",
    ]
    for variant, actions in (("Desktop", large_actions), ("Compact", small_actions)):
        for source, target, kind in actions:
            lines.append(f"    if view.Name == '{variant}' then")
            lines.append(f"        table.insert(bindings, {{'{source}', '{target}', '{kind}'}})")
            lines.append("    end")
    lines.extend([
        "    for _, binding in ipairs(bindings) do",
        "        local button = view:FindFirstChild(binding[1])",
        "        local target = view:FindFirstChild(binding[2])",
        "        if button and target then",
        "            button.Activated:Connect(function()",
        "                if binding[3] == 'toggle' then target.Visible = not target.Visible",
        "                elseif binding[3] == 'show' then target.Visible = true",
        "                elseif binding[3] == 'hide' then target.Visible = false end",
        "            end)",
        "        end",
        "    end",
        "end",
        "workspace:GetPropertyChangedSignal('CurrentCamera'):Connect(function()",
        "    local camera = workspace.CurrentCamera",
        "    if camera then camera:GetPropertyChangedSignal('ViewportSize'):Connect(updateViewport) end",
        "    updateViewport()",
        "end)",
        "if workspace.CurrentCamera then",
        "    workspace.CurrentCamera:GetPropertyChangedSignal('ViewportSize'):Connect(updateViewport)",
        "end",
        "updateViewport()",
    ])
    _property(sp, "ProtectedString", "Source", "\n".join(lines))
    xml_text = ET.tostring(root, encoding="unicode", xml_declaration=False)
    return '<?xml version="1.0" encoding="utf-8"?>\n' + xml_text, warnings1 + warnings2


def build_interface(spec: dict, directory: str, desktop=(1280, 720),
                    compact=(390, 844)) -> dict:
    """Generate actual web HTML and Roblox .rbxmx, plus traceable layout manifests."""
    validate_spec(spec)
    for component in spec["components"]:
        if component["kind"] == "progress":
            value = component.get("value", 0)
            if type(value) not in (int, float) or not 0 <= value <= 1:
                raise ValueError(f"progress value must be between 0 and 1: {component['id']}")
    layouts = {"desktop": plan_layout(spec, *desktop),
               "compact": plan_layout(spec, *compact)}
    if not layouts["desktop"]["valid"] or not layouts["compact"]["valid"]:
        raise ValueError("required components cannot fit: " + json.dumps(
            {k: v["required_unplaced"] for k,v in layouts.items()}))
    html, hw = _html(spec, layouts["desktop"], layouts["compact"])
    rbxmx, rw = _roblox(spec, layouts["desktop"], layouts["compact"])
    colors = _colors(spec)
    contrast = contrast_ratio(colors["text"], colors["surface"])
    warnings = sorted(set(hw + rw))
    if contrast < 4.5:
        warnings.append("text/surface token contrast below 4.5:1 (opaque colors); inspect real compositing")
    output = Path(directory)
    output.mkdir(parents=True, exist_ok=True)
    (output / "index.html").write_text(html, encoding="utf-8")
    (output / "SENSE_UI.rbxmx").write_text(rbxmx, encoding="utf-8")
    (output / "layout.json").write_text(json.dumps(layouts, indent=2), encoding="utf-8")
    manifest = {
        "name": spec["name"], "artifacts": ["index.html", "SENSE_UI.rbxmx", "layout.json"],
        "desktop": list(desktop), "compact": list(compact),
        "unplaced": {k: v["unplaced"] for k, v in layouts.items()},
        "token_contrast_ratio": contrast, "warnings": warnings,
        "behavior": "Only show/hide/toggle local panels are bound. Other actions are non-interactive.",
        "verification": "Artifact generation only; inspect web runtime and Roblox Studio separately.",
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
