# Use SENSE in an existing project

Install SENSE into a virtual environment from a reviewed checkout (see the README). Run `sense doctor` to find optional local tools. It does not run them or test connections.

## Agent Skills: Codex and Claude Code

Use an explicit project path, preview the operation and then apply:

```sh
sense install-skills --target codex --root /path/to/project
sense install-skills --target codex --root /path/to/project --apply
sense install-skills --target claude --root /path/to/project
sense install-skills --target claude --root /path/to/project --apply
```

Codex discovers project skills under `.agents/skills/`; Claude Code uses `.claude/skills/`. The installer copies SENSE skill directories and references (no hooks or MCP configuration). To undo, review the created paths, then remove only the SENSE directories you installed. Restart the agent in the project and ask it to use the relevant named skill for a real task. Skills are instructions, not a security boundary; verify agent output and permissions. See [Codex skills](https://developers.openai.com/codex/skills/) and [Claude Code skills](https://code.claude.com/docs/en/skills).

## Try a local model

Install Ollama separately and obtain a small local model compatible with your machine. If its local server is running, replace MODEL_NAME with an installed model:

```sh
echo "Explain a Python list in one sentence." | sense-ecosystem chat ollama:MODEL_NAME
```

No model is included. No model runs until requested. Local gateways may forward content upstream, so do not use OmniRoute or FreeLLMAPI unless you approve that recipient and understand its cost/data policy. See [external tooling](EXTERNAL-TOOLING.md).

## Use the context selector

```sh
sense context "purchase validation" --root . --file README.md --file AGENTS.md --max-chars 600
```

Use files you have permission to inspect. The selector emits text locally as JSON; snippets are not automatically sent to any model. Common credential paths are refused but arbitrary files can still contain secrets. The budget counts snippet characters, not JSON overhead or tokens. Review selected context before sharing.

## Interface tooling

`sense-interface --help` exposes the existing native interface commands. On a checkout use `sense-interface build examples/interface/studs-simulator.json --out dist/studs-ui`. Screenshot analysis requires the optional `.[visual]` installation extra. Test generated GUI runtime separately.
