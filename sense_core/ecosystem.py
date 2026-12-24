"""Opt-in integrations. No downloads, global configuration or implicit model calls."""
from __future__ import annotations

import argparse
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from dataclasses import dataclass

ROOT = Path(__file__).resolve().parents[1]
MAX_RESPONSE = 2_000_000
ENDPOINTS = {"ollama": 11434, "omniroute": 20128, "freellmapi": 3001}
SOURCES = {
    "sculta": "https://github.com/wrong-nebula/sculta",
    "ponytail": "https://github.com/DietrichGebert/ponytail",
    "graphify": "https://github.com/Graphify-Labs/graphify",
    "agent-skills": "https://github.com/agentskills/agentskills",
    "ollama": "https://github.com/ollama/ollama",
    "omniroute": "https://github.com/cheaper-inference/OmniRoute",
    "freellmapi": "https://github.com/tashfeenahmed/freellmapi",
    "ecc": "https://github.com/affaan-m/ECC",
}


class IntegrationError(RuntimeError):
    pass


class ProviderUnavailable(IntegrationError):
    """Only connection errors and temporary HTTP failures qualify for fallback."""


@dataclass(frozen=True)
class ModelTarget:
    provider: str
    model: str

    def __post_init__(self):
        if self.provider not in ENDPOINTS or not self.model.strip() or len(self.model) > 200:
            raise ValueError("invalid provider or model")

    @classmethod
    def parse(cls, value):
        provider, sep, model = value.partition(":")
        if not sep:
            raise ValueError("target must be provider:model")
        return cls(provider, model)


def _port(provider):
    port = int(os.environ.get(f"SENSE_{provider.upper()}_PORT", ENDPOINTS[provider]))
    if not 1 <= port <= 65535:
        raise ValueError("invalid local port")
    return port


def _chat(target, prompt, max_tokens, timeout):
    provider = target.provider
    key = os.environ.get(f"SENSE_{provider.upper()}_KEY")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    body = json.dumps({"model": target.model, "messages": [{"role": "user", "content": prompt}],
                       "stream": False, "max_tokens": max_tokens})
    # Literal loopback, no proxy inheritance, redirect following or remote URL overrides.
    conn = http.client.HTTPConnection("127.0.0.1", _port(provider), timeout=timeout)
    try:
        conn.request("POST", "/v1/chat/completions", body, headers)
        response = conn.getresponse()
        if response.status in (408, 429, 502, 503, 504):
            raise ProviderUnavailable(f"{provider} temporarily unavailable (HTTP {response.status})")
        if response.status != 200:
            raise IntegrationError(f"{provider} rejected request (HTTP {response.status})")
        raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise IntegrationError("provider response exceeds limit")
        try:
            data = json.loads(raw)
            answer = data["choices"][0]["message"]["content"]
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError("no text")
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            raise IntegrationError("invalid text response") from exc
        usage = data.get("usage")
        usage = {k: usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                 if isinstance(usage, dict) and type(usage.get(k)) is int and usage[k] >= 0}
        return {"provider": provider, "model": target.model, "text": answer,
                "reported_usage": usage, "verified": False}
    except (OSError, http.client.HTTPException) as exc:
        raise ProviderUnavailable(f"{provider} connection failed") from exc
    finally:
        conn.close()


def chat(targets, prompt, *, allow_gateway=False, max_tokens=512, timeout=60):
    """Explicit ordered fallback. Gate every potential recipient before any request."""
    targets = tuple(targets)
    if not 1 <= len(targets) <= 3 or len(set(targets)) != len(targets):
        raise ValueError("provide 1-3 distinct model targets")
    if not allow_gateway and any(t.provider != "ollama" for t in targets):
        raise PermissionError("gateway may send prompts upstream; explicit --allow-gateway required")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 32_000:
        raise ValueError("prompt must contain 1-32000 characters")
    if not 1 <= max_tokens <= 4096 or not 1 <= timeout <= 180:
        raise ValueError("invalid request budget")
    failures = []
    for target in targets:
        try:
            result = _chat(target, prompt, max_tokens, timeout)
            result["fallbacks"] = failures
            return result
        except ProviderUnavailable as exc:
            failures.append(str(exc))
    raise ProviderUnavailable("; ".join(failures))


def _tool(name, arguments, cwd, timeout, extra_env=None):
    executable = shutil.which(name)
    if not executable:
        raise IntegrationError(f"{name} not installed; see {SOURCES[name]}")
    # This is a trusted local executable, not an OS sandbox. Avoid shell commands.
    env = os.environ.copy()
    env.update(extra_env or {})
    try:
        done = subprocess.run([executable, *arguments], cwd=cwd, env=env, shell=False,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise IntegrationError(f"{name} failed to run or timed out") from exc
    if done.returncode != 0:
        raise IntegrationError(f"{name} exited {done.returncode}; inspect locally")
    return done.stdout


def graph_query(root, question, budget=1200):
    root = Path(root).resolve(strict=True)
    if not root.is_dir() or not (root / "graphify-out" / "graph.json").is_file():
        raise IntegrationError("build and review a local Graphify graph first (graphify-out/graph.json)")
    if not question.strip() or question.startswith("-") or len(question) > 2000 or not 1 <= budget <= 4000:
        raise ValueError("invalid query or budget")
    return _tool("graphify", ["query", question, "--budget", str(budget)], root, 60,
                 {"GRAPHIFY_QUERY_LOG_DISABLE": "1"})[:24_000]


def sculta_export(root, source, output):
    """Export a user-reviewed DSL file to a new GLB; never overwrite existing files."""
    root = Path(root).resolve(strict=True)
    source = (root / source).resolve(strict=True)
    output = (root / output).resolve()
    if (not source.is_relative_to(root) or not output.is_relative_to(root)
            or source.suffix != ".sculta" or output.suffix != ".glb"
            or not source.is_file() or source.stat().st_size > 128_000):
        raise ValueError("use a workspace .sculta source and .glb output")
    if output.exists() or not output.parent.is_dir():
        raise ValueError("choose a new output in an existing workspace directory")
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        artifact = Path(temp) / "model.glb"
        _tool("sculta", ["eval", "--strict", "--out", str(artifact), str(source)], root, 120)
        if not artifact.is_file():
            raise IntegrationError("Sculta produced no artifact")
        with artifact.open("rb") as f:
            header = f.read(12)
            if (len(header) != 12 or header[:4] != b"glTF" or int.from_bytes(header[4:8], "little") != 2
                    or int.from_bytes(header[8:], "little") != artifact.stat().st_size
                    or not 12 < artifact.stat().st_size <= 100_000_000):
                raise IntegrationError("invalid or oversized GLB artifact")
            f.seek(0)
            with output.open("xb") as target:
                shutil.copyfileobj(f, target)
    return str(output)


def skills_root():
    checkout = ROOT / "skills"
    if (ROOT / "pyproject.toml").is_file() and checkout.is_dir():
        return checkout
    installed = Path(sysconfig.get_path("data")) / "share" / "sense" / "skills"
    return installed if installed.is_dir() else checkout


def discover_skills(root=None):
    """Read only the simple metadata of SENSE-owned Agent Skills (no execution)."""
    root = Path(root if root is not None else skills_root()).resolve(strict=True)
    result = []
    for path in sorted(root.glob("*/SKILL.md")):
        if not path.resolve().is_relative_to(root) or path.stat().st_size > 128_000:
            continue
        parts = path.read_text(encoding="utf-8").split("---", 2)
        if len(parts) != 3 or parts[0].strip():
            continue
        fields = dict(re.findall(r"^(name|description):[ \t]*(.+)$", parts[1], re.MULTILINE))
        name, desc = fields.get("name", ""), fields.get("description", "").strip("\"'")
        if name == path.parent.name and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) and len(name) <= 64 and 0 < len(desc) <= 1024:
            result.append({"name": name, "description": desc, "path": str(path)})
    return result


def doctor():
    return {"sources": SOURCES, "executables": {n: shutil.which(n) for n in ("sculta", "graphify", "ollama", "codex", "claude")},
            "providers": {n: {"port": _port(n), "configured_key": bool(os.environ.get(f"SENSE_{n.upper()}_KEY")),
                               "status": "not probed"} for n in ENDPOINTS},
            "skills": discover_skills(), "network_checked": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    sub.add_parser("skills")
    graph = sub.add_parser("graph-query")
    graph.add_argument("question")
    graph.add_argument("--root", default=".")
    graph.add_argument("--budget", type=int, default=1200)
    model = sub.add_parser("sculta-export")
    model.add_argument("source")
    model.add_argument("output")
    model.add_argument("--root", default=".")
    llm = sub.add_parser("chat")
    llm.add_argument("target")
    llm.add_argument("--fallback", action="append", default=[])
    llm.add_argument("--allow-gateway", action="store_true")
    llm.add_argument("--max-tokens", type=int, default=512)
    llm.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor": result = doctor()
        elif args.command == "skills": result = discover_skills()
        elif args.command == "graph-query": result = graph_query(args.root, args.question, args.budget)
        elif args.command == "sculta-export": result = sculta_export(args.root, args.source, args.output)
        else:
            result = chat([ModelTarget.parse(v) for v in [args.target, *args.fallback]],
                          sys.stdin.read(32_001), allow_gateway=args.allow_gateway,
                          max_tokens=args.max_tokens, timeout=args.timeout)
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0
    except (IntegrationError, ValueError, OSError) as exc:
        print(f"SENSE: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
