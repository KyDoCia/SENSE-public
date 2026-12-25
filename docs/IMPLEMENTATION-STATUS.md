# SENSE — Implementation status

## Portable skills
- Interface Engineering: reusable skill **plus executable P0 utilities**: visual screenshot statistics (optional Pillow), priority-aware desktop/compact layout, generated self-contained HTML and authored Roblox ScreenGui model, and pixel-level screenshot regression. GitHub CI includes sample build and XML parsing; no Studio playtest or full visual-design automation has been performed. See [guide](INTERFACE-ENGINEERING.md).

- UI Migration: restricted native Roblox `Instance.new()` static GUI conversion, authored `.rbxmx` + preserved Luau controller + audit report. Not a full Luau parser or proof of runtime parity; Studio validation is still required.


## Implemented in Python standard library
- Native capability-based dispatcher with task permission checks and in-memory audit.
- Optional JSONL audit persistence (not transactional; no cross-process locking).
- Bounded thread pool for concurrent handlers; pending-job cancellation only.
- Deterministic lexical context selection with character budget (not semantic or token budgeting).
- Constrained file read/write workspace wrapper (not a process or OS sandbox).
- Append-only JSONL experience records (unverified claims, not autonomous learning).
- Configurable opt-in subprocess CLI adapter (no automatic Codex/Claude integration).
- Local doctor, no-op setup and unittest command.
- Unit tests and GitHub Actions workflow.

- Local native stdio MCP with explicit manifest and optional memory tools; real Python SDK interoperability tested. Actual editor-client integrations remain untested.

## Not complete / do not claim production-ready
- No general independent evidence validator for arbitrary agent claims; native preflight and explicit command evidence cover only their documented scope.
- No live Codex or Claude integration test; project-local skill copying is implemented.
- No hard sandbox, tool interception, security isolation or secret redaction.
- Fixed recipe checkpoint/resume with SQLite worker claims and historical tool evidence is implemented. Arbitrary task DAG, autonomous coding, automatic crash takeover, running-task cancellation and generic rollback are not implemented.
- No REA executable adapter, reverse-engineering engine or diagram renderer.
- Character-budget benchmarks are implemented; no real model token accounting, advanced indexing or model-based retrieval.
- Installable Python wheel and console entry points; no native Windows installer or published registry release.
- No end-to-end runtime tests in the user's Windows environment.

## Run
From repository root on Python 3.10+:
```powershell
python scripts/sense.py doctor
python scripts/sense.py setup --dry-run
python scripts/sense.py test
```


## Optional ecosystem integration slice

`python -m sense_core.ecosystem` implements local explicit Sculta/Graphify CLI calls, native skill metadata discovery and loopback OpenAI-compatible model requests with bounded explicit fallbacks. Additional SENSE-native scope and review skills are informed by Ponytail and ECC. See [EXTERNAL-TOOLING.md](EXTERNAL-TOOLING.md). Live native Sculta 0.5.0 and Blender 4.3.2 were verified on Linux in the creative chain. Ollama/gateways have loopback protocol tests, not real inference tests. Graphify has an adapter test, not a live graph query. See [agent team](AGENT-TEAM.md).


## Verified changes and browser runtime

- Explicit text edits with per-file SHA-256 preconditions, private SQLite recovery journal, and process-exit regression. No automatic patch generation or arbitrary command execution.
- Optional Playwright Chromium gate for static sites, with checkpointed workflow evidence and a mandatory live CI fixture. See [verified changes](VERIFIED-CHANGES.md) for limits. Windows recovery, live backend, editor and model-inference integration remain separate validation targets.
