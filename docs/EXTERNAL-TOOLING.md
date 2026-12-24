# External tooling — optional ecosystem adapters

SENSE remains the orchestrator. These integrations use documented interfaces or SENSE-native instructions; no upstream code is vendored, downloaded or installed automatically. All tools are optional.

| Project | Upstream | Adoption |
| --- | --- | --- |
| Sculta | https://github.com/wrong-nebula/sculta | separate native CLI; strict GLB export (GPL-3.0-or-later upstream) |
| Ponytail | https://github.com/DietrichGebert/ponytail | original scope-optimizer skill; upstream MIT |
| Graphify | https://github.com/Graphify-Labs/graphify | local query adapter for existing index; upstream Apache-2.0/MIT listings |
| Agent Skills | https://github.com/agentskills/agentskills | existing portable format, metadata discovery; upstream code Apache-2.0, docs CC-BY-4.0 |
| Ollama | https://github.com/ollama/ollama | local OpenAI-compatible chat interface; model licenses vary |
| OmniRoute | https://github.com/cheaper-inference/OmniRoute | explicitly authorized gateway; upstream MIT |
| FreeLLMAPI | https://github.com/tashfeenahmed/freellmapi | explicitly authorized experimental gateway; upstream MIT, provider terms apply |
| ECC | https://github.com/affaan-m/ECC | original engineering-review skill; upstream MIT |

Source descriptions/licenses reviewed on 2026-12-20 at repository/documentation level, not a complete code or license audit. No upstream revisions bundled. Review and pin actual releases before installation. The skills are independent SENSE instructions, not a full implementation of external harnesses.

## Windows / local setup

From repository root, Python 3.10+ (no extra Python packages for the adapters):

```powershell
python -m sense_core.ecosystem doctor
python -m sense_core.ecosystem skills
python scripts/validate_skills.py
python -m unittest discover -s tests -v
```

`doctor` locates executables and lists configured ports/skill metadata; it makes no network probe. Install tools separately using verified upstream release instructions. Native Sculta must expose `sculta` on PATH; Graphify CLI package is `graphifyy`. Verify hashes/releases and review configuration before execution; no global agent settings are changed by SENSE. Skills can be loaded selectively by an Agent Skills-compatible client from `skills/`.

### Sculta

Prepare a reviewed original `.sculta` file and an existing output directory in the workspace:

```powershell
python -m sense_core.ecosystem sculta-export examples/sculta/box.sculta model.glb
```

The adapter runs the native CLI with strict evaluation and checks the GLB container header/length before copying it to a new file. It does not validate mesh quality or automatically import assets into Studio. An external executable is trusted code, not sandboxed. The separate opt-in creative pipeline now performs actual Blender import/export and strict preflight; no automatic Roblox import. See [agent team](AGENT-TEAM.md).

### Graphify

Use the upstream Graphify local-only workflow to build `graphify-out/graph.json` in the project of interest. Review exclusions for secret files, generated files and private data; do not configure cloud extraction for confidential projects. SENSE queries the existing graph; it does not create, refresh, commit or upload one. Graphify results can be stale and must be checked against the source.

```powershell
python -m sense_core.ecosystem graph-query "Where is the task dispatcher?" --root . --budget 1200
```

### Model adapters

Start Ollama separately; choose a downloaded model appropriate for RAM/VRAM and ensure the server is local-only (disable cloud features, e.g. follow Ollama Local FAQ). Specify its exact installed model name. SENSE sends only the supplied stdin prompt, not any repository file automatically.

```powershell
"Explain a binary search in one sentence" | python -m sense_core.ecosystem chat ollama:YOUR_LOCAL_MODEL --max-tokens 128
```

OmniRoute and FreeLLMAPI are optional local gateways which **may** forward data to cloud providers. Install and configure them separately using their own documentation, and use only legitimate free tiers with billable routes disabled. Do not use FreeLLMAPI beyond its intended personal experimentation without checking provider conditions. Set the gateway key locally in an environment variable (`SENSE_OMNIROUTE_KEY` or `SENSE_FREELLMAPI_KEY`); don't commit keys or paste secrets into prompts. Local default ports: Ollama 11434, OmniRoute 20128, FreeLLMAPI 3001. Override the ports using `SENSE_OLLAMA_PORT`, `SENSE_OMNIROUTE_PORT`, `SENSE_FREELLMAPI_PORT` if required. No URL other than literal loopback is accepted. A local gateway or Ollama server can itself forward requests; loopback does not prove privacy.

```powershell
"Return a short greeting" | python -m sense_core.ecosystem chat omniroute:YOUR_REVIEWED_FREE_MODEL --allow-gateway --max-tokens 64
"Return a short greeting" | python -m sense_core.ecosystem chat freellmapi:YOUR_REVIEWED_FREE_MODEL --allow-gateway --max-tokens 64
```

Optional `--fallback provider:model` can be repeated (maximum 3 targets total). Every gateway requires explicit consent before any request; retries only occur across explicitly listed targets after connection or selected temporary HTTP failures. Authentication errors, invalid responses and other HTTP errors stop the operation. A timed-out request may already have consumed quota. No automatic paid fallback or API-key acquisition; the user must verify upstream cost policy. `max_tokens` is a requested output cap, not a billing guarantee. Usage is provider-reported and not a benchmark. Responses are unverified text, never automatically executed.

## Current limits

- Local adapter and unit verification only. Live installations, model pulls, real gateway authentication, actual Graphify queries must be smoke-tested on the user's workstation; native Sculta 0.5.0 and Blender 4.3.2 were tested together on Linux after installing audited versions.
- No automatically installed Ponytail/ECC harness; native scoped skills are available. No autonomous agent hooks, persistent model routing metrics or hard process sandbox.
- The free-tier quotas vary over time; neither these gateways nor local models guarantee unlimited inference at frontier-model quality. Offline mode is subject to hardware capacity.
