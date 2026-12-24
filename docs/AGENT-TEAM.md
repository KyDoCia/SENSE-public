# SENSE Agent Team

Four specialists plus a deterministic keyword router (Portuguese and English).
The role can always be overridden. Each profile has its own directory under
agents/ with a versioned agent.json and PROMPT.md. The wheel includes these
files and existing Agent Skills. Plans and model runs load only the selected
role's skills, not every skill or all repository content.

## Local-first commands

    sense agent list
    sense agent plan "Crie um site responsivo" --review
    sense agent plan "Modele um palco no Blender" --role creative
    sense agent run "Review a backend design" --target ollama:YOUR_INSTALLED_MODEL --review

Plan is offline unless an explicit Graphify root is supplied. Run invokes the
existing loopback OpenAI-compatible adapter. The optional reviewer receives
the bounded first proposal, treated as untrusted data. A human must review
the proposal and execute any actual code/tool commands. No model output is
executed, and there is no automatic file access or autonomous multi-agent tool
loop. With --review each stage gets the configured requested max-token budget;
each stage may try at most three explicitly supplied targets. Actual billing
and privacy depend on the configured provider. Gateway use requires
--allow-gateway and reviewed free routes; no paid fallback is enabled by SENSE.

An already-built reviewed Graphify graph can be queried:

    sense agent plan "Where is purchase validation?" --graph-root .
    sense agent run "Where is purchase validation?" --graph-root . --share-graph --target ollama:YOUR_INSTALLED_MODEL

Graph results can be stale. Sharing graph hints may expose project data;
--share-graph is required for model forwarding. Inspect the graph first and
avoid sending confidential content to gateways. Use Ollama in local-only mode.

## Integration map

| Upstream | SENSE use | Verified status |
|---|---|---|
| [Sculta](https://github.com/wrong-nebula/sculta) | Strict native geometry export then Blender pipeline | Real 0.5.0 Linux test |
| [Ponytail](https://github.com/DietrichGebert/ponytail) | Original SENSE scope-optimizer skill | Bundled skill loaded |
| [Graphify](https://github.com/Graphify-Labs/graphify) | Opt-in query of existing graph as bounded context | Adapter/mocked graph query; live tool not tested |
| [Agent Skills](https://github.com/agentskills/agentskills) | Portable skill metadata and instructions | Registry and wheel tests |
| [Ollama](https://github.com/ollama/ollama) | Explicit local inference target | Loopback protocol tested, no real model inference |
| [OmniRoute](https://github.com/cheaper-inference/OmniRoute) | Explicit optional gateway/fallback | Loopback protocol tested; free routes must be verified |
| [FreeLLMAPI](https://github.com/tashfeenahmed/freellmapi) | Optional personal experimentation gateway | Loopback protocol tested; upstream terms apply |
| [ECC](https://github.com/affaan-m/ECC) | Original SENSE review procedure | Bundled skill and specialist prompt loaded |

No upstream source is copied or bundled; tools are separately installed and
licensed. Sculta is GPL-3.0, SENSE does not link its implementation. The original
SENSE skills are informed by the upstream projects, not the full upstream harnesses.

## Actual creative production

Install official Sculta and Blender separately, put their executables on PATH,
and review the input before invocation. Official Sculta release instructions:
https://github.com/wrong-nebula/sculta/releases/tag/v0.5.0 .
Review and verify release digests. Never execute an arbitrary install script or
download a dependency from a model's response.

From source checkout:

    sense creative build examples/sculta/box.sculta delivery --spin --allow-blender --max-triangles 100000

Or use a reviewed original GLB as input (no Sculta required):

    sense creative build assets/model.glb delivery --spin --allow-blender

Pipeline:
1. Sculta strict export, if requested; input GLB structural and triangle gate.
2. Trusted fixed Blender worker imports GLB, preserves imported hierarchy and
   adds optional common-pivot turntable (48 frames at 24 fps).
3. Save editable scene.blend and export model.glb with animations.
4. Inspect both outputs using the existing native preflight; reject errors,
   warnings, missing geometry and exceeded budgets.
5. Publish a new directory containing scene.blend, model.glb,
   sense.preflight.json and report.json (SHA-256 and file sizes).

This is not arbitrary text-to-3D generation, a rigging system, a material/UV
quality check or render review. The simple rotation is intended for a static
model showcase; existing animated scenes need manual review. Blender can load
linked content; the pipeline is explicit trusted execution, not sandboxed.
The source hash detects a changed primary source, not concurrent dependency
changes. Output hashes are reproducibility evidence, not a signed attestation.

## Live verification

    python scripts/test_creative_chain.py

Sculta 0.5.0 (official Linux x86_64 release, SHA-256 verified against the
GitHub release metadata) + Blender 4.3.2: original box DSL -> 12 triangles ->
editable Blender scene and GLB -> 49 verified keyframe times, 2 seconds of
animation; 2/2 gates. The runner also checks no overwrite and failed budget
does not publish. This fixture does not establish arbitrary-model fidelity.
