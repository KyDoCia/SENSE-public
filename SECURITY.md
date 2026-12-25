# Security policy

SENSE is an early-stage developer tool, not an isolation boundary. Only the current reviewed source version receives best-effort fixes.

## Report privately

Use GitHub private vulnerability reporting if enabled. Otherwise request a private contact channel from the maintainer without posting sensitive details. Include affected commit, minimal safe reproduction, impact and suggested mitigation. Remove keys and private source from reports. Never test against other users' systems without authorization.

## Trust model

The workflow database is project-private and may contain task text and model drafts. Ignore .sense/ in Git. MCP is read-only; historical task/evidence disclosure is opt-in via --expose-memory, and tool results can be forwarded by the client. Recovered workflows require confirmation the previous worker stopped. SQLite fencing does not terminate external tools. Evidence hashes are not signed attestations.

Agent runs send only the explicit task, bundled prompts/skills and explicitly approved Graphify hints; provider responses are never executed. Review mode is a separate model call, not a security or correctness approval. The creative build explicitly executes trusted Sculta/Blender binaries and files, outside an OS sandbox; use only reviewed source and tools. Outputs are new files after strict preflight, with source and output hashes (not signatures).

Creative preflight native checks read only local files and do not fetch external URLs. Reports may expose project-relative filenames. Explicit --allow-blender starts Blender on trusted scenes only, with autoexec disabled; it is not a sandbox, and Blender or linked resources may have effects beyond native checks. Never load an untrusted scene.

The audit command excludes common sensitive paths, skips symlinks and unsupported files, and reports redacted recognizable credential matches only. A clean report is not proof of security. Project filenames, relative paths, and line positions may still be confidential. Explicit `--verify` commands can execute arbitrary trusted local code, have access to the process environment and are not sandboxed; they may produce effects or contact external services. Output is suppressed rather than stored, but an invoked command may write its own logs. Review reports before sharing.


- Local diagnostic, context and benchmark commands do not invoke external models. Skill installation previews by default, requires explicit application, and refuses existing skill directories.
- File selection blocks traversal, symlinks and several common credential paths, but cannot identify every secret, hard link or concurrent filesystem change. Review content yourself.
- Python handler permissions and Workspace checks are cooperative, not an OS sandbox. Trusted handlers and subprocess executables may access their environment, files and network.
- External adapters are explicitly invoked. A loopback gateway can still send upstream or incur charges. Review its own access, settings and pricing.
- Never execute provider responses as code, use real credentials in tests, or put confidential data into JSONL journals.
- Agent outputs and evidence strings are unverified until independently checked.

The initial release checklist includes dependency and license review, secret scanning of the proposed snapshot and a separate review of history. No guarantee of complete security or production readiness is made.

## Change and browser boundaries

`change apply` and `change rollback` explicitly mutate reviewed local text files; the SQLite journal contains plaintext source backups in `.sense/`. Never commit it or share it with an external provider. Hash guards and per-file replacement are not multi-file atomicity or protection against concurrent external editors. `browser --allow-browser` runs trusted JavaScript from the specified static output directory; request interception is not OS sandboxing. Keep private files outside that root. See [the detailed guide](docs/VERIFIED-CHANGES.md).
