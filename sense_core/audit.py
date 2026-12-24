"""Read-only bounded project survey and optional explicitly requested verification."""
from __future__ import annotations

from collections import Counter
import os
from pathlib import Path
import re
import stat
import subprocess
import time

SKIP_DIRS = {".git", ".hg", ".svn", ".venv", "venv", "node_modules", "vendor", "dist", "build",
             "__pycache__", ".cache", ".sense", ".ssh", ".aws", "coverage", ".next", "target"}
SENSITIVE_NAMES = {".npmrc", ".pypirc", "credentials", "credentials.json", "id_rsa", "id_ed25519"}
SENSITIVE_SUFFIXES = {".pem", ".key", ".p12", ".pfx"}
TEXT_SUFFIXES = {".py", ".js", ".jsx", ".ts", ".tsx", ".luau", ".lua", ".go", ".rs", ".java", ".cs",
                 ".c", ".cpp", ".h", ".hpp", ".rb", ".php", ".sh", ".ps1", ".json", ".toml",
                 ".yaml", ".yml", ".ini", ".cfg", ".md", ".txt", ".html", ".css", ".sql", ".xml", ".svelte", ".vue"}
TEXT_NAMES = {"Dockerfile", "Makefile", "README", "LICENSE", ".gitignore", "AGENTS.md", "requirements.txt"}
# Patterns are deliberately limited to recognizable credential formats.
RULES = {
    "github-token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b"),
    "aws-access-key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "private-key-header": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "api-key-format": re.compile(r"\bsk-(?:proj-|ant-api\d+-)?[A-Za-z0-9_-]{30,}\b"),
    "credential-url": re.compile(r"https?://[^\s/:]+:[^\s/@]+@"),
}
MANIFESTS = {"pyproject.toml": "Python", "requirements.txt": "Python", "package.json": "JavaScript/TypeScript",
             "Cargo.toml": "Rust", "go.mod": "Go", "default.project.json": "Roblox/Rojo",
             "aftman.toml": "Roblox toolchain", "pesde.toml": "Luau", "pom.xml": "Java",
             "Gemfile": "Ruby", "composer.json": "PHP"}
MAX_FILE_BYTES = 131_072
MAX_ENTRIES = 20_000
MAX_FINDINGS = 100


def _excluded(name):
    lower = name.lower()
    return lower in SKIP_DIRS or lower.endswith(".egg-info")


def _sensitive(name):
    return (name.lower() in SENSITIVE_NAMES or name.lower().startswith(".env")
            or Path(name).suffix.lower() in SENSITIVE_SUFFIXES)


def _read_text(path, byte_budget):
    # lstat excludes symlinks, FIFOs, devices and sockets. This is not an OS sandbox.
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        return None, "nonregular", 0
    if info.st_size > MAX_FILE_BYTES or info.st_size > byte_budget:
        return None, "size_limit", 0
    with path.open("rb") as handle:
        raw = handle.read(min(MAX_FILE_BYTES, byte_budget) + 1)
    if len(raw) > MAX_FILE_BYTES or len(raw) > byte_budget:
        return None, "size_limit", len(raw)
    if b"\x00" in raw:
        return None, "binary", len(raw)
    try:
        return raw.decode("utf-8"), None, len(raw)
    except UnicodeDecodeError:
        return None, "encoding", len(raw)


def audit_project(root, query="", *, max_files=500, max_bytes=8_000_000, max_results=12):
    root = Path(root).resolve(strict=True)
    if not root.is_dir() or not 1 <= max_files <= 5000 or not 1 <= max_bytes <= 32_000_000:
        raise ValueError("invalid project directory or audit budget")
    if len(query) > 2000 or not 1 <= max_results <= 50:
        raise ValueError("invalid query or result budget")
    terms = {x.casefold() for x in re.findall(r"[\w-]{2,}", query)}
    queue = [root]
    counts = Counter()
    languages = Counter()
    skipped = Counter()
    manifests = []
    tests = []
    findings = []
    ranked = []
    files = entries = total_bytes = findings_count = 0
    limited = False
    while queue:
        directory = queue.pop()
        try:
            # Do not materialize a giant directory before checking the entry budget.
            with os.scandir(directory) as scan:
                children = []
                for entry in scan:
                    if entries >= MAX_ENTRIES:
                        limited = True
                        break
                    entries += 1
                    children.append(entry)
        except OSError:
            skipped["unreadable"] += 1
            continue
        children.sort(key=lambda entry: entry.name)
        for entry in children:
            path = Path(entry.path)
            name = entry.name
            relative = path.relative_to(root).as_posix()
            try:
                if entry.is_symlink() or not path.resolve(strict=True).is_relative_to(root):
                    skipped["symlink"] += 1
                    continue
                if _excluded(name) or _sensitive(name):
                    skipped["excluded"] += 1
                    continue
                # Hidden folders are not traversed except useful project configuration.
                if entry.is_dir(follow_symlinks=False):
                    if name.startswith(".") and name not in {".github", ".agents", ".claude"}:
                        skipped["excluded"] += 1
                    else:
                        queue.append(path)
                    continue
                if not entry.is_file(follow_symlinks=False):
                    skipped["nonregular"] += 1
                    continue
                suffix = path.suffix.lower()
                if suffix not in TEXT_SUFFIXES and name not in TEXT_NAMES and name not in MANIFESTS:
                    skipped["unsupported"] += 1
                    continue
                if files >= max_files or total_bytes >= max_bytes:
                    limited = True
                    break
                text, reason, consumed = _read_text(path, max_bytes - total_bytes)
                total_bytes += consumed
                if reason:
                    skipped[reason] += 1
                    continue
                files += 1
                counts[suffix or name] += 1
                if name in MANIFESTS:
                    manifests.append({"path": relative, "ecosystem": MANIFESTS[name]})
                    languages[MANIFESTS[name]] += 1
                if name.startswith("test_") or name.endswith(("_test.py", ".test.js", ".test.ts", ".spec.ts", ".spec.js", "_test.go")):
                    tests.append(relative)
                matches = 0
                locations = []
                for number, line in enumerate(text.splitlines(), 1):
                    for rule, pattern in RULES.items():
                        if pattern.search(line):
                            findings_count += 1
                            if len(findings) < MAX_FINDINGS:
                                findings.append({"rule": rule, "path": relative, "line": number,
                                                 "status": "potential", "value": "[REDACTED]"})
                    if terms:
                        folded = line.casefold()
                        hits = sum(term in folded for term in terms)
                        if hits:
                            matches += hits
                            if len(locations) < 5:
                                locations.append(number)
                if terms:
                    path_hits = sum(term in relative.casefold() for term in terms)
                    if matches or path_hits:
                        ranked.append({"path": relative, "score": matches + 3 * path_hits, "lines": locations})
            except (OSError, ValueError):
                skipped["unreadable"] += 1
        if limited:
            break
    ranked.sort(key=lambda item: (-item["score"], item["path"]))
    # A result only describes the actual examined scope, not repository-wide security.
    return {
        "schema_version": 1, "files_scanned": files, "bytes_read": total_bytes, "entries_seen": entries,
        "limits_reached": limited, "skipped": dict(sorted(skipped.items())),
        "file_types": dict(sorted(counts.items())), "ecosystems": sorted(languages),
        "manifests": sorted(manifests, key=lambda item: item["path"]),
        "test_candidates": sorted(tests)[:100], "test_candidate_count": len(tests),
        "potential_credential_findings": findings, "potential_credential_count": findings_count,
        "finding_limit_reached": findings_count > len(findings), "relevant_files": ranked[:max_results],
        "network_used_by_scan": False, "source_snippets_included": False,
        "verification": {"status": "not_requested"},
        "limitations": ["Only supported, bounded, readable text files; known generated/sensitive paths excluded, not Git ignore rules.",
                        "Credential matches are heuristic; no vulnerability or secret-free certification.",
                        "Relevance is lexical, not semantic. File and line references only."],
    }


def verify_command(root, command, timeout=60):
    """Execute only explicitly supplied argv. No shell expansion or captured secrets."""
    root = Path(root).resolve(strict=True)
    if not root.is_dir() or not command or len(command) > 100 or not 1 <= timeout <= 300:
        raise ValueError("invalid verification command or timeout")
    # An executable can run arbitrary code and spawn descendants. This is not a sandbox.
    started = time.monotonic()
    try:
        result = subprocess.run(command, cwd=root, shell=False, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=timeout, check=False)
        status = "passed" if result.returncode == 0 else "failed"
        code = result.returncode
    except subprocess.TimeoutExpired:
        status, code = "timed_out", None
    except OSError:
        status, code = "unavailable", None
    return {"status": status, "exit_code": code, "elapsed_seconds": round(time.monotonic() - started, 3),
            "output_captured": False, "network_restricted": False}
