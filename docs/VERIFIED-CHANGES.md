# Hash-guarded changes and browser verification

Two independent capabilities are available without a model or API key. They are deliberately explicit: no agent response is executed or applied automatically, and no write-capable tool is exposed over MCP.

## Recoverable text edits

Use a fresh Git branch and review a manifest before applying it. It contains version 1 and a `files` array (1–16 entries). Each entry has `path` (relative, existing parent directory), `before_sha256` (SHA-256 of the exact current bytes, or `null` to create a new file), and `content` (complete new UTF-8 text). No deletes, binary edits, permission changes or arbitrary shell snippets. A failure to match the checksum prevents all writes. Keep manifests and journals containing private source out of Git.

    python -c "import hashlib; from pathlib import Path; print(hashlib.sha256(Path('app.js').read_bytes()).hexdigest())"
    sense change preview --root . --manifest reviewed-change.json
    sense change apply --root . --manifest reviewed-change.json
    sense change list --root .
    sense change rollback --root . CHANGE_ID

`preview` does not create a journal. `apply` records before/after bytes in `.sense/changes.sqlite3` before writing; individual replacements are atomic, with file fsync and POSIX directory fsync. The SQLite transaction serializes SENSE writers. A killed process leaves a prepared record; use `list` then `rollback` only after confirming the original operation has stopped. Interrupted rollbacks can be retried. If an external edit differs from both recorded versions, rollback refuses before touching any files. New files are exclusively created. Preserve a Git backup: this is **not** a multi-file filesystem transaction, not a lock against other editors, and cannot detect an external edit that happens between the last comparison and replacement or changes that later return to identical bytes. Do not edit concurrently. Local journal contents are plaintext source backups, not encrypted; protect the workspace and its filesystem permissions. `list` shows up to 100 newest changes; retain IDs. Windows-specific recovery and power-loss durability are not yet validated.

## Browser gate (static frontend only)

Install optional free tooling in the project's virtual environment:

    python -m pip install '.[browser]'
    python -m playwright install chromium

Create `browser.json` in the static web output directory:

```json
{
  "version": 1,
  "entry": "index.html",
  "viewports": [{"width": 1280, "height": 720}, {"width": 375, "height": 812}],
  "steps": [
    {"action": "fill", "selector": "#name", "value": "SENSE"},
    {"action": "click", "selector": "#save"},
    {"action": "expect_text", "selector": "#result", "value": "SENSE"}
  ]
}
```

    sense browser --root dist --manifest dist/browser.json --allow-browser
    sense workflow start "Verify website interaction" --root dist --browser-manifest browser.json --allow-browser
    sense workflow resume WORKFLOW_ID --root dist --allow-browser

Use 1–4 viewports and up to 20 actions, including `expect_visible`. Chromium loads real HTML, CSS and JavaScript using a synthetic local origin (`http://sense.test`); the route handler serves bounded regular files from the specified static output directory, not a live external site. It fails on blocked external requests, WebSocket attempts, missing assets, JavaScript/console errors, failed assertions, popups and horizontal overflow. No raw console messages or private input values are reported. Missing Chromium is an unavailable/failed gate, not a pass. The workflow stores current pass/fail evidence, independently from any model proposal.

This is not an accessibility audit, visual-quality estimate, load benchmark, backend test, or complete website security scanner. Browser HTTP/WebSocket routing is not OS network isolation. Execute only trusted websites; serve a dedicated public static-output directory without private files. The runtime checks cover the manifest steps and a short settling window, not all possible asynchronous behavior. Do not use for unknown untrusted JavaScript. Follow with real backend, device and accessibility tests where applicable.

## Reproduce

    python -m unittest discover -s tests -v
    python scripts/test_browser_runtime.py

The browser job exercises real desktop/mobile interactions, a JavaScript exception, blocked external network request, missing image, horizontal overflow, and failed-workflow recovery. The change tests include forced process exit after a real write and subsequent restoration. CI runs the browser job separately; a mock test is not proof of Chromium execution.
