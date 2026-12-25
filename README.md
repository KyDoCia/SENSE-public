# SENSE — Engineering Toolkit

Version 0.1.0 · MIT · Early-stage, local-first tooling

**SENSE is a universal, project-independent hybrid multi-agent system for coordinating specialized agents, modular capabilities, and reusable experience.** It is not a Roblox framework, horror framework, or a single-project assistant. Any domain can contribute optional capabilities and evidence about what worked, what failed, and under which conditions. The platform must not assume a particular language, tool, model provider, or project.

## Quick start (Python 3.10+)

From a reviewed checkout, create an isolated virtual environment:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\sense.exe doctor
.\.venv\Scripts\sense.exe demo
.\.venv\Scripts\sense.exe benchmark
```

On macOS/Linux: `python3 -m venv .venv && .venv/bin/python -m pip install .`, then use `.venv/bin/sense`. The core has no runtime package dependencies, no API key requirement, and no automatic network requests. Pip may need build tools unless they are already cached. Package installation is from source; no public PyPI release is claimed.

With the environment activated:

```sh
sense skills
sense context "permission" --file sense_core/runtime.py --max-chars 800
sense install-skills --target codex --root .
sense install-skills --target claude --root .
```

The skill installation commands are previews by default. Add `--apply` to copy the skills into the chosen project, never into global agent settings. Existing skill directories are not overwritten. Review them before starting a new agent session. See [agent integration](docs/QUICKSTART.md) and [security limitations](SECURITY.md).

## Verified changes and website interaction

Preview and apply explicit, hash-guarded text edits with durable rollback, then verify real static frontend interactions at desktop/mobile sizes. Both tools are local-first, with explicit authorization and fail-closed checks. No model is required. See [verified changes and browser guide](docs/VERIFIED-CHANGES.md) for install commands, example manifests, recovery and limits.

## MCP and resumable workflows

Run a read-only MCP server with a trusted project directory:

    sense mcp --root . --manifest sense.preflight.json

Run a native delivery workflow with SQLite checkpoints and historical evidence:

    sense workflow start "Verify website" --root . --manifest sense.preflight.json
    sense workflow resume WORKFLOW_ID --root .
    sense workflow memory "website" --root .

An optional model proposal and review, or actual Sculta/Blender production,
can be explicitly selected. No model text is automatically executed.
See [MCP setup](docs/MCP.md) and [workflow guide](docs/AUTONOMOUS-WORKFLOW.md).

## Specialist agent team + creative pipeline

Four bundled specialist profiles (engineering, interface, creative and review), with
versioned prompts and selective skill loading. Route a task offline, or explicitly
run a proposal and optional review through a configured model target.

    sense agent list
    sense agent plan "Build a Blender scene" --review
    sense agent run "Review a backend design" --target ollama:YOUR_MODEL --review

The tool does not execute model responses. For actual 3D production, install the
official Sculta and Blender executables separately and run:

    sense creative build examples/sculta/box.sculta delivery --spin --allow-blender

This creates a new editable Blender scene, an animated GLB and a hash-backed
preflight report; failed gates do not publish a delivery. See the
[agent team guide](docs/AGENT-TEAM.md) and trust boundaries.

## Creative delivery preflight

One machine-readable release gate for static websites, glTF/GLB models and trusted Blender scenes. Validate file dependencies, asset budgets, mesh structure and stored animation evidence locally, without an AI subscription. A failed or skipped check produces a nonzero exit status.

    python examples/creative-preflight/build_demo.py --out creative-demo
    sense preflight --root creative-demo --strict-warnings

The optional Blender integration exercises a real source scene, exported animation and website together. Run the integration script with Blender on PATH. See [Creative preflight](docs/CREATIVE-PREFLIGHT.md) for manifest fields, trust boundaries and precise coverage.

## One-command project audit

Open a trusted project and get a bounded local engineering report:

```sh
sense audit --root . --query "purchase validation"
```

SENSE maps recognized ecosystems and test candidates, locates relevant files and line numbers, and flags recognizable credential formats without printing matched values. No LLM or external service is required by the scanner. The report distinguishes incomplete coverage, potential findings, and checks not run.

To combine the scan with an explicitly trusted verification command:

```sh
sense audit --root . --query "permission dispatch" --strict --verify python -m unittest discover -s tests -q
```

Verification executes the specified program (which may modify files or use network access); only use trusted projects and commands. No automatic test or package execution occurs. See [Project audit](docs/PROJECT-AUDIT.md) for output and limits.

## What works today

| Capability | Status |
| --- | --- |
| Project inventory, redacted credential pattern checks, relevance ranking and opt-in verification | Tested Python CLI |
| Bounded lexical context selection and explicit local file reads | Tested Python CLI |
| Permission-aware dispatch and local experience journal | Tested native Python primitives |
| Six documented portable agent skills | Packaged and copy-tested; live agent execution not tested |
| Ollama, OmniRoute, FreeLLMAPI, Graphify and Sculta adapters | Opt-in; mocked tests, external services not tested live |
| Interface layout, authored GUI generation and migration | Tested generators; Studio playtest outstanding |

[Benchmarks](docs/BENCHMARKS.md) report reproducible character-budget measurements, not token savings or model quality. [Contribute](CONTRIBUTING.md) · [Security](SECURITY.md) · [Roadmap](docs/ROADMAP.md).

## Principles

- **Universal core:** capability discovery, explicit contracts, scoped context, verification, and evidence-based learning.
- **Optional modules:** any domain-specific functionality lives in an independent module; no module defines SENSE's identity.
- **Evidence before conclusions:** capture successes, failures, conditions, verification status, and counterexamples. Never promote a single anecdote into a universal rule.
- **No hidden autonomy:** instructions alone do not persist experiences or learn across sessions. An agent must explicitly read/write a durable registry to enable that behavior.
- **Composable and reversible:** modules can be added, disabled, replaced, or retired without changing the universal core.
- **Efficient by measurement:** token, time, and code savings are hypotheses until benchmarked.

## Multi-agent architecture

The [hybrid architecture contract](docs/ARCHITECTURE.md) defines central orchestration, bounded local autonomy, permission-safe delegation and evidence-based completion. [Agent roles](agents/README.md) describe initial specialists. These documents define the target architecture. The native Python dispatcher and bounded worker pool implement a small local subset, not a complete autonomous orchestrator.

## Executable native foundation

A dependency-free Python core lives in `sense_core/`: permission-aware task dispatch and bounded lexical context selection. Run `python -m unittest discover -s tests -v` from the repository root (Python 3.10+). See [scope, installation and limitations](docs/NATIVE-FOUNDATION.md). It does not install or invoke external agents automatically. Project-local skill installation is supported; agent runtime behavior still needs live validation.

## Available skills

- [Context Intelligence](skills/context-intelligence/SKILL.md): scoped context and concise task planning.
- [Implementation Assurance](skills/implementation-assurance/SKILL.md): evidence-based verification and regression prevention.
- [Interface Engineering](skills/interface-engineering/SKILL.md): professional UI/UX for Roblox, web, desktop and mobile, with **four executable P0 tools** for visual metrics, responsive layout planning, artifact generation and pixel regression. See [interface tooling guide](docs/INTERFACE-ENGINEERING.md).

Skills use the [Agent Skills specification](https://agentskills.io/specification) and can be installed into compatible agents. They are reusable instructions, not a continuously running service.

## Interface Engineering quick start

```bash
python -m sense_interface doctor
python -m sense_interface layout examples/interface/studs-simulator.json --viewport 1280x720
python -m sense_interface build examples/interface/studs-simulator.json --out dist/studs-ui
# Optional Pillow (screenshot analysis/comparison):
python -m pip install "Pillow>=10,<13"
python -m sense_interface analyze screenshot.png
python -m sense_interface compare reference.png actual.png --diff dist/diff.png
```

The build emits browser HTML, an authored Roblox `ScreenGui` model (`.rbxmx`), layout coordinates and a manifest. Import the model into Studio and validate runtime behavior separately. Only local panel visibility actions are wired; game services are **not** implemented by the generator. 

## UI Migration (Roblox)

A conservative native migration tool converts simple `Instance.new()` GUI builders to an authored `ScreenGui` (`.rbxmx`) plus a Luau controller preserving existing event and runtime logic. Complex or dynamic construction is rejected for manual review, not silently rewritten. The original source remains untouched.

```powershell
python -m sense_interface migrate examples/interface/migration/legacy-hud.client.luau --out dist/migrated-hud --dry-run
python -m sense_interface migrate examples/interface/migration/legacy-hud.client.luau --out dist/migrated-hud
```

See [UI Migration workflow](docs/UI-MIGRATION.md). Roblox Studio import and playtesting remain mandatory for actual behavior validation.

## Experience model

[Experience Registry specification](docs/EXPERIENCE.md) describes evidence and scope. The native `ExperienceStore` implements explicit append/list operations over JSONL, not autonomous learning, verified evidence, or semantic retrieval.

## Validation

Run `python scripts/validate_skills.py` for structural skill checks. This does not validate any runtime behavior. Roblox Studio and automated Luau tests have not been verified for this public edition.

## Optional ecosystem integrations

[External tooling guide](docs/EXTERNAL-TOOLING.md): Sculta strict GLB export, Graphify local graph queries, discovery of Agent Skills, Ollama and explicitly authorized OmniRoute/FreeLLMAPI chat adapters, and original Ponytail/ECC-inspired engineering skills. Run `python -m sense_core.ecosystem doctor` from the repository root. External binaries/services must be installed separately; no keys, downloads, global configuration or cloud calls occur by default.
