"""Visual measurements for SENSE Interface Engineering.

Pixel analysis supports screenshot triage and regression detection, not semantic
understanding, OCR, or automatic aesthetic judgments. Requires optional Pillow.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path


def _pillow():
    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        raise RuntimeError("Screenshot analysis requires Pillow: python -m pip install Pillow") from exc
    return Image, ImageDraw


def contrast_ratio(foreground: str, background: str) -> float:
    """Calculate WCAG-style contrast ratio for two opaque #RRGGBB colors."""
    def luminance(code):
        if (not isinstance(code, str) or len(code) != 7 or code[0] != "#"
                or any(d not in "0123456789abcdefABCDEF" for d in code[1:])):
            raise ValueError("colors must be #RRGGBB")
        channels = [int(code[i:i+2], 16) / 255 for i in (1, 3, 5)]
        transformed = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
                       for v in channels]
        return .2126*transformed[0] + .7152*transformed[1] + .0722*transformed[2]
    a, b = sorted((luminance(foreground), luminance(background)), reverse=True)
    return round((a + .05) / (b + .05), 2)


def _read(path):
    Image, _ = _pillow()
    with Image.open(path) as source:
        if source.width * source.height > 24_000_000:
            raise ValueError("image exceeds 24 megapixel safety limit")
        return source.convert("RGB")


def analyze_image(path: str) -> dict:
    """Return approximate palette and spatial-detail metrics, never guessed UI labels."""
    Image, _ = _pillow()
    source = _read(path)
    image = source.copy()
    image.thumbnail((360, 360), Image.Resampling.BILINEAR)
    width, height = image.size
    pixels = image.load()
    quantized = Counter()
    detail = [[0, 0] for _ in range(9)]
    brightness = 0.0
    saturation = 0.0
    for y in range(height):
        for x in range(width):
            r, g, b = pixels[x, y]
            quantized[(r//32, g//32, b//32)] += 1
            brightness += .2126*r + .7152*g + .0722*b
            saturation += max(r, g, b) - min(r, g, b)
            cell = min(2, (y*3)//height)*3 + min(2, (x*3)//width)
            detail[cell][1] += 1
            if x > 0 and y > 0:
                left = pixels[x-1, y]
                up = pixels[x, y-1]
                delta = max(sum(abs(a-b) for a,b in zip((r,g,b), left)),
                            sum(abs(a-b) for a,b in zip((r,g,b), up)))
                if delta >= 90:
                    detail[cell][0] += 1
    total = width * height
    colors = []
    for bucket, count in quantized.most_common(6):
        hex_color = "#" + "".join(f"{min(255, value*32+16):02X}" for value in bucket)
        colors.append({"color": hex_color, "share": round(count / total, 4)})
    labels = ["top-left", "top-center", "top-right",
              "middle-left", "center", "middle-right",
              "bottom-left", "bottom-center", "bottom-right"]
    zones = {name: {"detail_ratio": round(edges / max(1, count), 4)}
             for name, (edges, count) in zip(labels, detail)}
    return {
        "path": str(Path(path)), "width": source.width, "height": source.height,
        "sampled_width": width, "sampled_height": height,
        "dominant_colors_approx": colors,
        "average_brightness": round(brightness / total / 255, 4),
        "average_saturation_proxy": round(saturation / total / 255, 4),
        "zones": zones,
        "limitations": ("Pixel statistics describe the whole screenshot, including scenery. "
                        "They do not identify UI controls, infer design intent or assess usability.")
    }


def compare_images(reference: str, actual: str, output_diff: str | None = None,
                   tolerance: int = 18, ignore_regions: list | None = None) -> dict:
    """Deterministic exact-alignment screenshot comparison with optional difference PNG.

    Differences require equal image dimensions. This is not perceptual similarity.
    ignore_regions are [x, y, width, height] rectangles in pixel coordinates.
    """
    if type(tolerance) is not int or not 0 <= tolerance <= 255:
        raise ValueError("tolerance must be an integer in 0..255")
    Image, _ = _pillow()
    a, b = _read(reference), _read(actual)
    if a.size != b.size:
        raise ValueError(f"screenshot sizes differ: {a.size} vs {b.size}")
    width, height = a.size
    regions = ignore_regions or []
    for item in regions:
        if (not isinstance(item, (list, tuple)) or len(item) != 4
                or any(type(v) is not int for v in item)):
            raise ValueError("ignore regions must be integer [x, y, width, height]")
        x, y, w, h = item
        if x < 0 or y < 0 or w < 0 or h < 0 or x+w > width or y+h > height:
            raise ValueError("ignore region leaves screenshot bounds")
    pixels_a, pixels_b = a.load(), b.load()
    diff = Image.new("RGB", a.size, (14, 18, 28)) if output_diff else None
    pixels_diff = diff.load() if diff else None
    changed = valid = total_delta = max_delta = 0
    for y in range(height):
        for x in range(width):
            if any(rx <= x < rx+rw and ry <= y < ry+rh
                   for rx, ry, rw, rh in regions):
                if pixels_diff: pixels_diff[x,y] = (35, 35, 40)
                continue
            valid += 1
            delta = sum(abs(aa-bb) for aa, bb in zip(pixels_a[x,y], pixels_b[x,y])) / 3
            total_delta += delta
            max_delta = max(max_delta, delta)
            if delta > tolerance:
                changed += 1
                if pixels_diff:
                    pixels_diff[x,y] = (255, min(255, int(delta)), 55)
            elif pixels_diff:
                shade = int(sum(pixels_b[x,y]) / 3 * .3)
                pixels_diff[x,y] = (shade, shade, shade)
    if output_diff:
        target = Path(output_diff)
        target.parent.mkdir(parents=True, exist_ok=True)
        diff.save(target, format="PNG")
    return {
        "width": width, "height": height, "compared_pixels": valid,
        "changed_pixels": changed,
        "changed_fraction": round(changed / valid, 6) if valid else 0.0,
        "mean_absolute_channel_error": round(total_delta / valid, 3) if valid else 0.0,
        "maximum_channel_mean_delta": round(max_delta, 3),
        "tolerance": tolerance,
        "diff_path": str(output_diff) if output_diff else None,
        "limitations": ("Pixel-level visual regression only: changes do not imply UX defects, "
                        "and matching screenshots cannot prove functional correctness.")
    }
