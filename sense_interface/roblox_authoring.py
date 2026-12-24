"""Reusable offline Roblox UI authoring primitives.

Builds real XML instances suitable for Studio/Rojo. The generated interface
contains no runtime Instance.new calls; runtime data rows clone authored
templates. These primitives deliberately have no Roblox Studio dependency.
"""
from __future__ import annotations

from pathlib import Path
import xml.etree.ElementTree as ET


def rgb(hex_color):
    if len(hex_color) != 7 or not hex_color.startswith("#"):
        raise ValueError(f"Expected #RRGGBB color: {hex_color}")
    return tuple(int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))


class StudioGui:
    def __init__(self):
        self.count = 0
        self.document = ET.Element("roblox", {"version": "4"})
        ET.SubElement(self.document, "External").text = "null"
        ET.SubElement(self.document, "External").text = "nil"

    def prop(self, item, kind, name, value):
        node = ET.SubElement(item.find("Properties"), kind, {"name": name})
        node.text = str(value)
        return node

    def node(self, parent, class_name, name):
        self.count += 1
        item = ET.SubElement(
            parent if parent is not None else self.document,
            "Item", {"class": class_name, "referent": f"SENSEBANK{self.count}"}
        )
        ET.SubElement(item, "Properties")
        self.prop(item, "string", "Name", name)
        return item

    def vec2(self, item, name, x, y):
        p = ET.SubElement(item.find("Properties"), "Vector2", {"name": name})
        ET.SubElement(p, "X").text = str(x)
        ET.SubElement(p, "Y").text = str(y)

    def udim2(self, item, name, xs, xo, ys, yo):
        p = ET.SubElement(item.find("Properties"), "UDim2", {"name": name})
        for tag, value in zip(("XS", "XO", "YS", "YO"), (xs, xo, ys, yo)):
            # Roblox UDim2 offsets are integer pixels; Python layout arithmetic
            # may temporarily produce floats during responsive calculations.
            if tag in ("XO", "YO"):
                value = int(round(value))
            ET.SubElement(p, tag).text = str(value)

    def color(self, item, name, code):
        p = ET.SubElement(item.find("Properties"), "Color3", {"name": name})
        for tag, value in zip(("R", "G", "B"), rgb(code)):
            ET.SubElement(p, tag).text = f"{value:.7f}"

    def font(self, item, weight=400):
        font = ET.SubElement(item.find("Properties"), "Font", {"name": "FontFace"})
        family = ET.SubElement(font, "Family")
        ET.SubElement(family, "url").text = "rbxasset://fonts/families/GothamSSm.json"
        ET.SubElement(font, "Weight").text = str(weight)
        ET.SubElement(font, "Style").text = "Normal"

    def corner(self, item, radius=12):
        c = self.node(item, "UICorner", "Corners")
        p = ET.SubElement(c.find("Properties"), "UDim", {"name": "CornerRadius"})
        ET.SubElement(p, "S").text = "0"
        ET.SubElement(p, "O").text = str(radius)

    def stroke(self, item, color="#27354D", thickness=1):
        s = self.node(item, "UIStroke", "Border")
        self.color(s, "Color", color)
        self.prop(s, "float", "Thickness", thickness)
        return s

    def gui(self, name):
        g = self.node(None, "ScreenGui", name)
        self.prop(g, "bool", "ResetOnSpawn", "false")
        self.prop(g, "bool", "IgnoreGuiInset", "false")
        self.prop(g, "bool", "Enabled", "true")
        return g

    def frame(self, parent, name, x, y, w, h, *, fill="#0F172A", alpha=0,
              radius=0, outline=None, visible=True, z=1, anchor=None,
              x_scale=0, y_scale=0, width_scale=0, height_scale=0):
        f = self.node(parent, "Frame", name)
        self.udim2(f, "Position", x_scale, x, y_scale, y)
        self.udim2(f, "Size", width_scale, w, height_scale, h)
        if anchor:
            self.vec2(f, "AnchorPoint", anchor[0], anchor[1])
        self.color(f, "BackgroundColor3", fill)
        self.prop(f, "float", "BackgroundTransparency", alpha)
        self.prop(f, "int", "BorderSizePixel", 0)
        self.prop(f, "int", "ZIndex", z)
        self.prop(f, "bool", "Visible", str(visible).lower())
        if radius:
            self.corner(f, radius)
        if outline:
            self.stroke(f, outline)
        return f

    def text(self, parent, name, caption, x, y, w, h, *,
             size=16, weight=400, color="#F4F7FC", align="left", z=2,
             alpha=1, fill="#0F172A", wrapped=False, visible=True):
        t = self.frame(parent, name, x, y, w, h, fill=fill, alpha=alpha,
                       z=z, visible=visible)
        # Frame -> TextLabel conversion retains placement and styling properties.
        t.set("class", "TextLabel")
        self.prop(t, "string", "Text", caption)
        self.color(t, "TextColor3", color)
        self.prop(t, "float", "TextSize", size)
        self.prop(t, "bool", "TextWrapped", str(wrapped).lower())
        self.prop(t, "token", "TextXAlignment", 0 if align == "left" else 1 if align == "right" else 2)
        self.prop(t, "token", "TextYAlignment", 1)
        self.font(t, weight)
        return t

    def button(self, parent, name, caption, x, y, w, h, *,
               fill="#18243B", color="#F7FAFF", size=15, weight=600,
               radius=11, outline=None, z=3):
        t = self.text(parent, name, caption, x, y, w, h, size=size,
                      weight=weight, color=color, align="center", z=z,
                      alpha=0, fill=fill)
        t.set("class", "TextButton")
        self.prop(t, "bool", "AutoButtonColor", "false")
        self.corner(t, radius)
        if outline:
            self.stroke(t, outline)
        return t

    def input(self, parent, name, placeholder, x, y, w, h, *, z=4):
        t = self.text(parent, name, "", x, y, w, h, size=16,
                      color="#F8FAFC", fill="#15243A", z=z)
        t.set("class", "TextBox")
        self.prop(t, "string", "PlaceholderText", placeholder)
        self.color(t, "PlaceholderColor3", "#76889F")
        self.prop(t, "bool", "ClearTextOnFocus", "false")
        self.prop(t, "bool", "MultiLine", "false")
        self.corner(t, 11)
        self.stroke(t, "#2F405A")
        return t

    def scroll(self, parent, name, x, y, w, h, z=3):
        r = self.frame(parent, name, x, y, w, h, alpha=1, z=z)
        r.set("class", "ScrollingFrame")
        self.udim2(r, "CanvasSize", 0, 0, 0, 0)
        self.prop(r, "float", "ScrollBarThickness", 4)
        self.color(r, "ScrollBarImageColor3", "#5F7897")
        self.prop(r, "bool", "ClipsDescendants", "true")
        return r

    def scale(self, parent, scale=1):
        s = self.node(parent, "UIScale", "ResponsiveScale")
        self.prop(s, "float", "Scale", scale)
        return s

    def save(self, path):
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        xml = '<?xml version="1.0" encoding="utf-8"?>\n'
        xml += ET.tostring(self.document, encoding="unicode")
        output.write_text(xml, encoding="utf-8")
        return output
