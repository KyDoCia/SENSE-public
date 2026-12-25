"""Run explicit, trusted static website scenarios in an isolated Chromium context."""
from __future__ import annotations

import argparse
import json
import mimetypes
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .changes import path_for
from .preflight import read_bounded

ORIGIN = "http://sense.test"
MAX_ASSET = 16 * 1024 * 1024
ALLOWED = {".html", ".htm", ".css", ".js", ".mjs", ".json", ".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".woff", ".woff2", ".ttf", ".wasm", ".avif"}


def manifest_check(m):
    if not isinstance(m, dict) or set(m) != {"version", "entry", "viewports", "steps"} or type(m["version"]) is not int or m["version"] != 1:
        raise ValueError("expected version 1 browser manifest")
    entry = m["entry"]
    if not isinstance(entry, str) or not entry.endswith((".html", ".htm")) or any(c in entry for c in "?#%"):
        raise ValueError("entry must be an explicit HTML file")
    views = m["viewports"]
    if not isinstance(views, list) or not 1 <= len(views) <= 4:
        raise ValueError("expected 1-4 viewports")
    for view in views:
        if not isinstance(view, dict) or set(view) != {"width", "height"} or any(type(v) is not int or not 200 <= v <= 3840 for v in view.values()):
            raise ValueError("invalid viewport")
    steps = m["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= 20:
        raise ValueError("expected 1-20 steps")
    for step in steps:
        if not isinstance(step, dict) or step.get("action") not in ("click", "fill", "expect_visible", "expect_text"):
            raise ValueError("unsupported action")
        fields = {"action", "selector"} | ({"value"} if step["action"] in ("fill", "expect_text") else set())
        if set(step) != fields or not isinstance(step["selector"], str) or not 1 <= len(step["selector"]) <= 300:
            raise ValueError("invalid selector or fields")
        if "value" in step and (not isinstance(step["value"], str) or len(step["value"]) > 2000):
            raise ValueError("invalid value")


def asset(root, url):
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.netloc != "sense.test":
        raise ValueError("external request")
    name = unquote(parts.path).lstrip("/") or "index.html"
    path = path_for(root, name)
    if path.suffix.lower() not in ALLOWED:
        raise ValueError("unsupported asset type")
    if not path.is_file():
        raise FileNotFoundError("asset missing")
    return read_bounded(path, MAX_ASSET), mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def check(root, manifest):
    manifest_check(manifest)
    root = Path(root).resolve(strict=True)
    if not root.is_dir() or not path_for(root, manifest["entry"]).is_file():
        raise ValueError("entry missing")
    try:
        from playwright.sync_api import sync_playwright, expect, Error
    except ImportError:
        return {"status": "unavailable", "reason": "install optional browser dependency"}
    scenarios = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--disable-background-networking", "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"])
            try:
                for view in manifest["viewports"]:
                    counts = {"external_requests": 0, "asset_errors": 0, "page_errors": 0, "console_errors": 0, "websockets": 0, "popups": 0}
                    issues, completed = [], 0
                    context = browser.new_context(viewport=view, service_workers="block", accept_downloads=False)
                    context.set_default_timeout(3000)
                    def count(key):
                        counts[key] += 1
                    def route_request(route):
                        request = route.request
                        if request.method not in ("GET", "HEAD") or not request.url.startswith(ORIGIN + "/"):
                            count("external_requests")
                            route.abort()
                            return
                        try:
                            data, mime = asset(root, request.url)
                        except (OSError, ValueError):
                            count("asset_errors")
                            route.fulfill(status=404, body="Not found")
                            return
                        route.fulfill(status=200, content_type=mime, body=data if request.method == "GET" else b"",
                                      headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})
                    def block_ws(ws):
                        count("websockets")
                        ws.close()
                    context.route("**/*", route_request)
                    context.route_web_socket("**/*", block_ws)
                    try:
                        page = context.new_page()
                        page.on("pageerror", lambda _: count("page_errors"))
                        page.on("console", lambda message: count("console_errors") if message.type == "error" else None)
                        page.on("popup", lambda popup: (count("popups"), popup.close()))
                        page.goto(ORIGIN + "/" + manifest["entry"], wait_until="load", timeout=10000)
                        for step in manifest["steps"]:
                            locator = page.locator(step["selector"])
                            action = step["action"]
                            if action == "click":
                                locator.click()
                            elif action == "fill":
                                locator.fill(step["value"])
                            elif action == "expect_visible":
                                expect(locator).to_be_visible(timeout=3000)
                            else:
                                expect(locator).to_have_text(step["value"], timeout=3000)
                            completed += 1
                        page.wait_for_timeout(250)
                        if page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1"):
                            issues.append("horizontal_overflow")
                        if not page.url.startswith(ORIGIN + "/"):
                            issues.append("navigation_outside_origin")
                    except (Error, AssertionError):
                        issues.append("navigation_or_step_failed")
                    finally:
                        context.close()
                    scenarios.append({"viewport": view, "completed_steps": completed, "issues": issues,
                                      "counts": counts, "status": "failed" if issues or any(counts.values()) else "passed"})
            finally:
                browser.close()
    except Error:
        return {"status": "unavailable", "reason": "browser setup or runtime failed", "scenarios": scenarios}
    return {"status": "passed" if all(s["status"] == "passed" for s in scenarios) else "failed", "scenarios": scenarios,
            "browser": "chromium", "network_policy": "intercepted HTTP and WebSocket requests; not an OS sandbox"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--allow-browser", action="store_true", help="execute trusted website scripts")
    args = parser.parse_args(argv)
    if not args.allow_browser:
        parser.error("explicit --allow-browser required")
    try:
        result = check(args.root, json.loads(read_bounded(Path(args.manifest), 128 * 1024)))
    except (ValueError, OSError) as exc:
        result = {"status": "failed", "error_type": type(exc).__name__}
    print(json.dumps(result, indent=2))
    return int(result["status"] != "passed")
