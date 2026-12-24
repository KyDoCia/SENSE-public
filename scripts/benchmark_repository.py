"""Repeatable retrieval check over reviewed SENSE-owned, real source files."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sense_core import ContextGateway

FILES = ("sense_core/runtime.py", "sense_core/experience.py", "sense_core/ecosystem.py",
         "sense_core/providers.py", "sense_core/security.py", "sense_core/cli.py")
CASES = (
    ("class TaskPool", "sense_core/runtime.py", "class TaskPool"),
    ("class ExperienceStore", "sense_core/experience.py", "class ExperienceStore"),
    ("def graph_query", "sense_core/ecosystem.py", "def graph_query"),
    ("class CLIProvider", "sense_core/providers.py", "class CLIProvider"),
    ("class Workspace", "sense_core/security.py", "class Workspace"),
    ("def install_skills", "sense_core/cli.py", "def install_skills"),
)


def run():
    docs = {path: (ROOT / path).read_text(encoding="utf-8") for path in FILES}
    results = []
    for query, path, marker in CASES:
        # Query the distinctive symbol only; the expected declaration is labeled separately.
        snippets = ContextGateway.select(query.split()[-1], docs, max_chars=800)
        results.append({"query": query.split()[-1], "expected_marker": marker, "expected_path": path,
                        "hit": marker in snippets.get(path, ""),
                        "selected_chars": sum(map(len, snippets.values()))})
    return {"fixture": "sense-source-v1", "cases": results,
            "hits": sum(r["hit"] for r in results), "total_cases": len(results),
            "full_context_chars": len(results) * sum(map(len, docs.values())),
            "selected_chars": sum(r["selected_chars"] for r in results),
            "model_tokens_measured": False}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
