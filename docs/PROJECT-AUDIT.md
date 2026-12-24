# Project audit

Start SENSE in a local project with:

```sh
sense audit --root . --query "purchase validation"
```

This is a deterministic, read-only scan of selected text files. It reports recognized manifest ecosystems, file-type counts, possible test files, and candidate paths/line positions ranked by matching query terms. It emits no source snippets or model calls. Credential findings include a rule ID, file and line, a potential status and a redacted value; the scanner cannot validate that a token is real.

## Options

- `--max-files`: 1–5000 read files (default 500).
- `--max-bytes`: 1–32,000,000 scanned bytes (default 8 MB).
- `--strict`: status 2 for potential credential findings, global budget limits, unreadable/oversize/encoding/binary eligible files. Expected excluded, unsupported and symlink paths are counted but do not fail strict mode.
- `--verify PROGRAM ARG ...`: must be the last option. Run the explicit command in the chosen project, without shell expansion; return elapsed time, exit code or timeout. Output is suppressed, not persisted. Only run trusted commands in trusted projects; the executable may access files, credentials, network or spawn descendants. Timeout is not process-tree isolation.
- `--timeout`: 1–300 seconds for verification (default 60).

Example (a project that uses Python's unittest):

```sh
sense audit --root . --query "permissions" --strict --verify python -m unittest discover -s tests -q
```

Exit codes: 0 report produced/no selected gate failed; 1 invalid input; 2 strict scan gate; 3 explicit verification failed, timed out or unavailable. A normal report with no verification does not assert tests passed.

## What this does not do

- Does not evaluate runtime behavior or automatically execute discovered test files.
- Does not interpret Git ignore rules; known generated directories, private-key files, common credentials, hidden directories (except relevant agent/CI config), symlinks, binary and unsupported file types are skipped. No historical or untracked/ignored Git state is inferred.
- No hard link, concurrency or OS sandbox guarantee. Use a trusted local checkout rather than an actively hostile filesystem.
- A limited pattern scan is not a secret scanner certification, dependency CVE scan, or security audit. No secret value is emitted, but paths may still be sensitive.
- Ranking is lexical, not a semantic dependency graph. Budget and skipped counts indicate coverage, not complete repository inspection.

Reports are local JSON. Review them before sending to any coding agent.
