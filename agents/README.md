# SENSE specialist team

Four runnable prompt profiles and one deterministic router. Each directory contains
a versioned agent.json (skills, purpose, integration and routing metadata) and
PROMPT.md (original SENSE instructions). These are not copies of upstream agents.

| Agent | Purpose | Main integrations |
|---|---|---|
| engineering | Software design/implementation proposals | Ponytail-style scope, Graphify query, Agent Skills, ECC-style review |
| interface | Website, game and app UI proposals | Interface engineering, scope, static preflight |
| creative | 3D geometry, Blender scenes and animation | Sculta, Blender, creative preflight |
| review | Independent review proposal | ECC-inspired assurance, optional Graphify |

All four can use explicitly chosen Ollama, OmniRoute or FreeLLMAPI targets through
the existing SENSE adapter. A review stage is optional and produces text, not a
verified pass. No model receives workspace files automatically. See
[team guide](../docs/AGENT-TEAM.md).
