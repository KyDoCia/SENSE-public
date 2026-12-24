"""Deterministic priority-aware placement with explicit overflow reporting.

Uses only the Python standard library. The planner makes no claims about
semantic design quality or actual Studio/browser visual correctness.
"""
from __future__ import annotations

import re

_ID = re.compile(r"^[a-z][a-z0-9-]{0,63}$")
_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
_REGIONS = {
    "top-left", "top-center", "top-right",
    "middle-left", "center", "middle-right",
    "bottom-left", "bottom-center", "bottom-right",
}
_KINDS = {"stat", "label", "button", "panel", "progress"}
_ACTIONS = {"toggle", "show", "hide"}


def validate_spec(spec: dict) -> dict:
    """Validate and normalize a JSON-compatible interface specification."""
    if not isinstance(spec, dict):
        raise ValueError("spec must be an object")
    if not isinstance(spec.get("name"), str) or not spec["name"].strip():
        raise ValueError("name is required")
    theme = spec.get("theme", {})
    if not isinstance(theme, dict):
        raise ValueError("theme must be an object")
    for key in ("surface", "text", "accent"):
        value = theme.get(key, {"surface": "#14213b", "text": "#ffffff",
                                "accent": "#38bdf8"}[key])
        if not isinstance(value, str) or not _COLOR.fullmatch(value):
            raise ValueError(f"invalid theme color: {key}")
    components = spec.get("components")
    if not isinstance(components, list) or not components:
        raise ValueError("components must be a nonempty list")
    ids = set()
    for component in components:
        if not isinstance(component, dict):
            raise ValueError("components must be objects")
        item_id = component.get("id")
        if not isinstance(item_id, str) or not _ID.fullmatch(item_id) or item_id in ids:
            raise ValueError(f"invalid or duplicate component id: {item_id}")
        ids.add(item_id)
        if component.get("kind") not in _KINDS:
            raise ValueError(f"invalid component kind: {item_id}")
        if component.get("region", "top-left") not in _REGIONS:
            raise ValueError(f"invalid region: {item_id}")
        if not isinstance(component.get("label"), str):
            raise ValueError(f"missing label: {item_id}")
        for key in ("width", "height"):
            value = component.get(key)
            if type(value) not in (int, float) or not 24 <= value <= 4096:
                raise ValueError(f"invalid {key}: {item_id}")
        for key in ("compact_width", "compact_height"):
            if key in component and (type(component[key]) not in (int, float)
                                     or not 24 <= component[key] <= 4096):
                raise ValueError(f"invalid {key}: {item_id}")
        if "priority" in component and (type(component["priority"]) is not int
                                         or not 0 <= component["priority"] <= 10):
            raise ValueError(f"invalid priority: {item_id}")
        if "optional" in component and not isinstance(component["optional"], bool):
            raise ValueError(f"optional must be boolean: {item_id}")
        if "initially_visible" in component and not isinstance(component["initially_visible"], bool):
            raise ValueError(f"initially_visible must be boolean: {item_id}")
        if "action" in component:
            action = component["action"]
            if not isinstance(action, dict) or set(action) != {"type", "target"}:
                raise ValueError(f"invalid action schema: {item_id}")
            if action["type"] not in _ACTIONS or not isinstance(action["target"], str):
                raise ValueError(f"invalid action: {item_id}")
            if component["kind"] != "button":
                raise ValueError(f"actions require button kind: {item_id}")
    for component in components:
        if "action" in component and component["action"]["target"] not in ids:
            raise ValueError(f"unknown action target: {component['id']}")
    for area in spec.get("protected_areas", []):
        if not isinstance(area, dict) or set(area) != {"x", "y", "width", "height"}:
            raise ValueError("protected area needs normalized x, y, width, height")
        if any(type(area[key]) not in (int, float) for key in area):
            raise ValueError("protected coordinates must be numeric")
        if any(not 0 <= area[key] <= 1 for key in area):
            raise ValueError("protected coordinates must be in 0..1")
        if area["x"] + area["width"] > 1 or area["y"] + area["height"] > 1:
            raise ValueError("protected area leaves viewport")
    return spec


def _intersects(a, b, gap=0):
    return (a["x"] < b["x"] + b["width"] + gap
            and a["x"] + a["width"] + gap > b["x"]
            and a["y"] < b["y"] + b["height"] + gap
            and a["y"] + a["height"] + gap > b["y"])


def _desired(region, width, height, w, h, margin):
    x = (margin if region.endswith("left") else
         width - margin - w if region.endswith("right") else (width-w)/2)
    y = (margin if region.startswith("top") else
         height-margin-h if region.startswith("bottom") else (height-h)/2)
    return int(round(x)), int(round(y))


def _positions(item, occupied, width, height, margin, gap):
    w, h = item["width"], item["height"]
    x_min, x_max = margin, width-margin-w
    y_min, y_max = margin, height-margin-h
    tx, ty = _desired(item["region"], width, height, w, h, margin)
    xs = {tx, x_min, x_max, (width-w)//2}
    ys = {ty, y_min, y_max, (height-h)//2}
    for rect in occupied:
        xs.update((rect["x"]+rect["width"]+gap, rect["x"]-w-gap))
        ys.update((rect["y"]+rect["height"]+gap, rect["y"]-h-gap))
    xs = [round(x) for x in xs if x_min <= x <= x_max]
    ys = [round(y) for y in ys if y_min <= y <= y_max]
    # Favor horizontal grouping for top/bottom actions, and vertical for side panels.
    horizontal = item["region"].startswith(("top", "bottom"))
    weight_x, weight_y = (1.0, 3.0) if horizontal else (3.0, 1.0)
    return sorted(((int(x), int(y)) for x in xs for y in ys),
                  key=lambda pos: (weight_x*abs(pos[0]-tx)+weight_y*abs(pos[1]-ty),
                                   abs(pos[1]-ty), abs(pos[0]-tx), pos))


def plan_layout(spec: dict, width=1280, height=720) -> dict:
    """Plan in viewport pixels. Required items that do not fit are reported, never dropped."""
    validate_spec(spec)
    if type(width) is not int or type(height) is not int or width < 320 or height < 240:
        raise ValueError("viewport must be integer pixels, at least 320x240")
    margin = int(spec.get("safe_margin", 18))
    gap = int(spec.get("gap", 10))
    if not 0 <= margin <= 128 or not 0 <= gap <= 64:
        raise ValueError("safe_margin or gap outside allowed range")
    compact = width < int(spec.get("compact_breakpoint", 700))
    protected = [
        {"x": round(a["x"]*width), "y": round(a["y"]*height),
         "width": round(a["width"]*width), "height": round(a["height"]*height)}
        for a in spec.get("protected_areas", [])
    ]
    items = sorted(enumerate(spec["components"]),
                   key=lambda pair: (-pair[1].get("priority", 5), pair[0]))
    placed, unplaced, hud_blocks, overlay_blocks = [], [], [], []
    for _, source in items:
        item = dict(source)
        item["region"] = item.get("region", "top-left")
        item["layer"] = item.get("layer", "hud")
        if item["layer"] not in ("hud", "overlay"):
            raise ValueError(f"invalid layer: {item['id']}")
        item["initially_visible"] = item.get("initially_visible", True)
        if compact and item.get("hide_on_compact", False):
            if item.get("optional", False):
                unplaced.append({"id": item["id"], "reason": "hidden on compact", "optional": True})
                continue
            raise ValueError(f"required component cannot hide on compact: {item['id']}")
        if compact:
            item["width"] = item.get("compact_width", item["width"])
            item["height"] = item.get("compact_height", item["height"])
        item["width"], item["height"] = int(item["width"]), int(item["height"])
        if item["width"] > width-2*margin or item["height"] > height-2*margin:
            unplaced.append({"id": item["id"], "reason": "too large", "optional": item.get("optional", False)})
            continue
        blocks = overlay_blocks if item["layer"] == "overlay" else hud_blocks
        obstacles = blocks + ([] if item["layer"] == "overlay" else protected)
        point = next(((x, y) for x, y in _positions(item, blocks, width, height, margin, gap)
                      if not any(_intersects({**item, "x":x, "y":y}, box, gap if box in blocks else 0)
                                 for box in obstacles)), None)
        if point is None:
            unplaced.append({"id": item["id"], "reason": "no free space", "optional": item.get("optional", False)})
        else:
            item["x"], item["y"] = point
            placed.append(item)
            # Hidden overlays are alternative modal states: they may share a
            # screen location because only a selected modal is meant to show.
            if not (item["layer"] == "overlay" and not item["initially_visible"]):
                blocks.append(item)
    # Restore specification order for deterministic visual stacking.
    order = {item["id"]: i for i, item in enumerate(spec["components"])}
    placed.sort(key=lambda item: order[item["id"]])
    required_unplaced = [item["id"] for item in unplaced if not item["optional"]]
    return {"name": spec["name"], "viewport": {"width": width, "height": height},
            "theme": spec.get("theme", {}), "components": placed,
            "unplaced": unplaced, "required_unplaced": required_unplaced,
            "protected_areas": protected, "compact": compact, "safe_margin": margin,
            "gap": gap, "valid": not required_unplaced}
