"""Real Chromium integration fixture. Missing browser or failed gate is a test failure."""
import json
from pathlib import Path
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sense_core.browser import check
from sense_core.workflow import create, resume, recall


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        document = '''<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><title>Fixture</title>
<style>body{margin:10px}input{max-width:90%}</style><input id="name"><button id="save">Save</button><p id="result">Ready</p>
<script src="app.js"></script>'''
        js = 'document.querySelector("#save").onclick=()=>document.querySelector("#result").textContent=document.querySelector("#name").value;'
        m = {"version": 1, "entry": "index.html", "viewports": [{"width": 1280, "height": 720}, {"width": 375, "height": 812}],
             "steps": [{"action": "fill", "selector": "#name", "value": "SENSE"}, {"action": "click", "selector": "#save"}, {"action": "expect_text", "selector": "#result", "value": "SENSE"}]}
        (root / "index.html").write_text(document)
        (root / "app.js").write_text(js)
        (root / "browser.json").write_text(json.dumps(m))
        run = create(root, "browser interaction fixture", browser_manifest="browser.json")
        (root / "app.js").write_text(js + '\nthrow new Error("fixture error");')
        failed = resume(root, run, allow_browser=True)
        assert failed["status"] == "failed", failed
        scenarios = failed["results"]["verify"]["verification"].get("scenarios", [])
        assert len(scenarios) == 2 and all(s["counts"]["page_errors"] > 0 for s in scenarios), failed
        (root / "app.js").write_text(js)
        passed = resume(root, run, allow_browser=True)
        assert passed["status"] == "passed", passed
        assert all(s["completed_steps"] == 3 for s in passed["results"]["verify"]["verification"]["scenarios"])
        assert [x["outcome"] for x in recall(root, "browser interaction")["matches"]] == ["passed", "failed"]
        (root / "index.html").write_text(document + '<img src="https://example.invalid/blocked.png"><div style="width:2000px">Overflow</div><img src="missing.png">')
        failure = check(root, m)
        assert failure["status"] == "failed", failure
        assert all(s["counts"]["external_requests"] and s["counts"]["asset_errors"] and "horizontal_overflow" in s["issues"] for s in failure["scenarios"]), failure
        print(json.dumps({"passed": True, "live_browser_scenarios": 6, "failure_modes": ["page error", "blocked request", "missing asset", "horizontal overflow"], "workflow_resume": True}))


if __name__ == "__main__":
    main()
