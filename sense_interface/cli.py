"""SENSE native UI diagnostics and artifact compiler CLI."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

from .layout import plan_layout
from .visual import analyze_image, compare_images
from .render import build_interface
from .migration import migrate_file


def _spec(path):
    file = Path(path)
    if file.stat().st_size > 1_000_000:
        raise ValueError("UI specs must be <=1 MB")
    return json.loads(file.read_text(encoding="utf-8"))


def _viewport(value):
    try:
        a, b = value.lower().split("x", 1)
        width, height = int(a), int(b)
        if width < 320 or height < 240:
            raise ValueError()
        return (width, height)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("viewport must be WIDTHxHEIGHT, >=320x240") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description="SENSE Interface Engineering (native)")
    sub = parser.add_subparsers(dest="command", required=True)
    doctor = sub.add_parser("doctor", help="check capabilities without installing anything")
    inspect = sub.add_parser("analyze", help="measure palette and image detail distribution")
    inspect.add_argument("image")
    layout = sub.add_parser("layout", help="plan positions without rendering")
    layout.add_argument("spec")
    layout.add_argument("--viewport", type=_viewport, default=(1280, 720))
    build = sub.add_parser("build", help="generate HTML and authored Roblox GUI")
    build.add_argument("spec")
    build.add_argument("--out", required=True)
    build.add_argument("--desktop", type=_viewport, default=(1280, 720))
    build.add_argument("--compact", type=_viewport, default=(390, 844))
    compare = sub.add_parser("compare", help="pixel regression comparison (not semantic UX)")
    compare.add_argument("reference")
    compare.add_argument("actual")
    compare.add_argument("--diff")
    compare.add_argument("--tolerance", type=int, default=18)
    compare.add_argument("--max-changed", type=float)
    compare.add_argument("--ignore", action="append", help="x,y,width,height exclusion rectangle")
    migrate = sub.add_parser("migrate", help="conservatively migrate Lua GUI constructors into Studio-authored ScreenGui")
    migrate.add_argument("source", help="existing .lua or .luau LocalScript")
    migrate.add_argument("--out", required=True, help="directory for migrated .rbxmx and controller")
    migrate.add_argument("--dry-run", action="store_true", help="analyze without writing output")
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor":
            result = {"python": sys.version.split()[0],
                      "pillow_available": importlib.util.find_spec("PIL") is not None,
                      "layout_and_generation": "available (stdlib)",
                      "roblox_ui_migration": "available for conservative static subset",
                      "screenshot_metrics": "available" if importlib.util.find_spec("PIL") else "requires Pillow",
                      "studio_runtime": "not checked"}
        elif args.command == "analyze":
            result = analyze_image(args.image)
        elif args.command == "layout":
            result = plan_layout(_spec(args.spec), *args.viewport)
        elif args.command == "build":
            result = build_interface(_spec(args.spec), args.out, args.desktop, args.compact)
        elif args.command == "migrate":
            result = migrate_file(args.source, args.out, dry_run=args.dry_run)
        else:
            regions = []
            for text in args.ignore or []:
                fields = text.split(",")
                if len(fields) != 4:
                    raise ValueError("--ignore expects x,y,width,height")
                regions.append([int(v) for v in fields])
            if args.max_changed is not None and not 0 <= args.max_changed <= 1:
                raise ValueError("--max-changed must be between 0 and 1")
            result = compare_images(args.reference, args.actual, args.diff,
                                    args.tolerance, regions)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.command == "layout" and not result["valid"]:
            return 2
        if (args.command == "compare" and args.max_changed is not None
                and result["changed_fraction"] > args.max_changed):
            return 2
        return 0
    except (ValueError, RuntimeError, OSError, json.JSONDecodeError) as exc:
        print(f"SENSE Interface error: {exc}", file=sys.stderr)
        return 1
