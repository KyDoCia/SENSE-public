"""Local-first SENSE commands. No implicit network access or model execution."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from . import Agent, ContextGateway, Dispatcher, Task
from .ecosystem import doctor, discover_skills, skills_root
from .audit import audit_project, verify_command
from .preflight import preflight

TARGETS = {"claude": ".claude", "codex": ".agents"}
MAX_FILE_BYTES = 131_072


def read_context(root, filenames):
    root = Path(root).resolve(strict=True)
    if not root.is_dir() or not 1 <= len(filenames) <= 20:
        raise ValueError("choose a project directory and 1-20 explicit files")
    docs = {}
    for name in filenames:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("file must be relative to project root")
        current = root
        for component in relative.parts:
            current = current / component
            lower = component.lower()
            if (current.is_symlink() or lower in {".git", ".ssh", ".aws", ".sense", ".npmrc", ".pypirc",
                                                  "credentials", "credentials.json", "id_rsa", "id_ed25519"}
                    or lower.startswith(".env") or current.suffix.lower() in {".pem", ".key", ".p12", ".pfx"}):
                raise ValueError("refusing symlink or common sensitive path")
        path = current.resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("file must be a regular in-project file")
        with path.open("rb") as handle:
            raw = handle.read(MAX_FILE_BYTES + 1)
        if len(raw) > MAX_FILE_BYTES or b"\x00" in raw:
            raise ValueError("file exceeds limit or is binary")
        docs[relative.as_posix()] = raw.decode("utf-8")
    return docs


def install_skills(root, target, apply=False):
    """Copy only known shipped documentation, never modify agent global settings."""
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("root must be a project directory")
    destination = root / TARGETS[target] / "skills"
    for parent in (destination.parent, destination):
        if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
            raise ValueError("unsafe skill directory")
    source = skills_root()
    skills = discover_skills(source)
    if not skills:
        raise ValueError("no SENSE skills found")
    plan = []
    for skill in skills:
        origin = source / skill["name"]
        dest = destination / skill["name"]
        if origin.is_symlink() or any(p.is_symlink() for p in origin.rglob("*")):
            raise ValueError("refusing symlinked skill source")
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(f"refusing to overwrite {dest}")
        # Scope the installer to documentation, not arbitrary local scripts,
        # hidden files or hooks that may happen to be present in a checkout.
        files = [origin / "SKILL.md"]
        files.extend(sorted((origin / "references").glob("*.md")))
        if any(not path.is_file() or path.stat().st_size > MAX_FILE_BYTES for path in files):
            raise ValueError("invalid skill documentation")
        plan.append((origin, dest, files))
    if apply:
        destination.mkdir(parents=True, exist_ok=True)
        for origin, dest, files in plan:
            dest.mkdir(exist_ok=False)
            for path in files:
                target_path = dest / path.relative_to(origin)
                target_path.parent.mkdir(parents=True, exist_ok=True)
                with target_path.open("xb") as output:
                    output.write(path.read_bytes())
    return {"target": target, "applied": apply, "skills": [str(dest.relative_to(root)) for _, dest, _ in plan]}


def demo():
    dispatcher = Dispatcher()
    dispatcher.register(Agent("reviewer", frozenset({"review"}), frozenset({"read"}),
                              lambda task: ("Local handler received bounded context", ("demo:synthetic",))))
    task = Task("demo", "Review example", "review", frozenset({"read"}),
                "Synthetic example; no model invoked.")
    return {"without_permission": asdict(dispatcher.execute(task)),
            "with_permission": asdict(dispatcher.execute(task, frozenset({"read"}))),
            "model_invoked": False}


def benchmark():
    """Deterministic synthetic retrieval cases. Characters are not model tokens."""
    docs = {f"module-{i}.txt": ("ordinary documentation and examples. " * 250) for i in range(10)}
    cases = [("lease_fencing", "lease_fencing rejects obsolete ownership"),
             ("revision_snapshot", "revision_snapshot keeps dirty mutations"),
             ("rate_window", "rate_window bounds requests per session"),
             ("spatial_bucket", "spatial_bucket selects neighboring entities")]
    for i, (_, marker) in enumerate(cases):
        docs[f"module-{i}.txt"] += "\n" + marker
    baseline = sum(map(len, docs.values()))
    results = []
    for query, marker in cases:
        selected = ContextGateway.select(query, docs, max_chars=512)
        size = sum(map(len, selected.values()))
        results.append({"query": query, "full_context_chars": baseline, "selected_chars": size,
                        "marker_retrieved": any(marker in snippet for snippet in selected.values())})
    full = baseline * len(cases)
    selected = sum(c["selected_chars"] for c in results)
    return {"fixture": "synthetic-v1", "cases": results, "hits": sum(c["marker_retrieved"] for c in results),
            "total_cases": len(cases), "full_context_chars": full, "selected_chars": selected,
            "character_reduction_percent": round(100 * (1 - selected / full), 2),
            "model_tokens_measured": False, "latency_measured": False}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "change":
        from .changes import main as change_main
        return change_main(argv[1:])
    if argv and argv[0] == "browser":
        from .browser import main as browser_main
        return browser_main(argv[1:])
    if argv and argv[0] == "agent":
        from .team import main as agent_main
        return agent_main(argv[1:])
    if argv and argv[0] == "creative":
        from .creative import main as creative_main
        return creative_main(argv[1:])
    if argv and argv[0] == "workflow":
        from .workflow import main as workflow_main
        return workflow_main(argv[1:])
    if argv and argv[0] == "mcp":
        from .mcp_server import main as mcp_main
        return mcp_main(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("change", help="preview, apply and recover hash-guarded changes")
    sub.add_parser("browser", help="run a trusted static site in Chromium")
    sub.add_parser("workflow", help="run, resume and recall local delivery workflows")
    sub.add_parser("mcp", help="serve local read-only MCP tools over stdio")
    sub.add_parser("agent", help="list, route and run specialist prompts")
    sub.add_parser("creative", help="build and verify a trusted 3D asset pipeline")
    sub.add_parser("doctor", help="inspect local tools without probing the network")
    sub.add_parser("skills", help="list bundled skills")
    sub.add_parser("demo", help="run deterministic permission-aware dispatch")
    sub.add_parser("benchmark", help="run reproducible context-retrieval fixture")
    audit = sub.add_parser("audit", help="survey project, flag possible secrets and locate task context")
    audit.add_argument("--root", default=".")
    audit.add_argument("--query", default="")
    audit.add_argument("--max-files", type=int, default=500)
    audit.add_argument("--max-bytes", type=int, default=8_000_000)
    audit.add_argument("--strict", action="store_true", help="nonzero exit for findings or incomplete scan")
    audit.add_argument("--timeout", type=int, default=60)
    audit.add_argument("--verify", nargs=argparse.REMAINDER, help="explicit trusted command (must be last)")
    delivery = sub.add_parser("preflight", help="validate website, glTF/GLB and trusted Blender deliverables")
    delivery.add_argument("--root", default=".")
    delivery.add_argument("--manifest", default="sense.preflight.json")
    delivery.add_argument("--allow-blender", action="store_true", help="explicitly load trusted .blend files")
    delivery.add_argument("--timeout", type=int, default=120)
    delivery.add_argument("--strict-warnings", action="store_true")
    context = sub.add_parser("context", help="select snippets from reviewed local files")
    context.add_argument("query")
    context.add_argument("--root", default=".")
    context.add_argument("--file", required=True, action="append")
    context.add_argument("--max-chars", type=int, default=2000)
    install = sub.add_parser("install-skills", help="preview project-local agent skills installation")
    install.add_argument("--target", choices=TARGETS, required=True)
    install.add_argument("--root", required=True)
    install.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor":
            result = doctor()
        elif args.command == "skills":
            result = discover_skills()
        elif args.command == "demo":
            result = demo()
        elif args.command == "benchmark":
            result = benchmark()
        elif args.command == "preflight":
            result = preflight(args.root, args.manifest, allow_blender=args.allow_blender, timeout=args.timeout)
            print(json.dumps(result, ensure_ascii=True, indent=2))
            return 0 if result["passed"] and not (args.strict_warnings and result["total_warnings"]) else 2
        elif args.command == "audit":
            result = audit_project(args.root, args.query, max_files=args.max_files, max_bytes=args.max_bytes)
            if args.verify is not None:
                result["verification"] = verify_command(args.root, args.verify, args.timeout)
            print(json.dumps(result, ensure_ascii=True, indent=2))
            if result["verification"]["status"] not in {"not_requested", "passed"}:
                return 3
            if args.strict and (result["potential_credential_count"] or result["limits_reached"]
                                or any(result["skipped"].get(key) for key in ("size_limit", "binary", "encoding", "unreadable"))):
                return 2
            return 0
        elif args.command == "install-skills":
            result = install_skills(args.root, args.target, args.apply)
        else:
            if not args.query.strip() or len(args.query) > 2000 or not 1 <= args.max_chars <= 32_000:
                raise ValueError("invalid query or character budget")
            result = ContextGateway.select(args.query, read_context(args.root, args.file), args.max_chars)
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0
    except (OSError, ValueError) as exc:
        print(f"SENSE: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
