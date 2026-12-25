"""Explicit, hash-guarded text changes with a durable local rollback journal."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import sqlite3
import stat
import tempfile
import uuid
from contextlib import contextmanager

from .preflight import read_bounded

MAX_FILE = 256 * 1024
MAX_MANIFEST = 4 * 1024 * 1024
DENIED = {"credentials", "credentials.json", "secrets", "secrets.json", "id_rsa", "id_ed25519", "node_modules", "venv"}


def path_for(root, name):
    if not isinstance(name, str) or not name or len(name) > 512:
        raise ValueError("invalid relative path")
    parts = name.split("/")
    path = root
    for part in parts:
        if (not part or part.startswith(".") or part.lower() in DENIED or
                part.endswith((".", " ")) or PureWindowsPath(part).is_reserved() or any(c in part for c in '\\:*?"<>|\x00\n\r') or
                Path(part).suffix.lower() in {".pem", ".key", ".p12", ".pfx"}):
            raise ValueError("unsafe or sensitive path")
        path = path / part
        if path.is_symlink() or getattr(path.stat() if path.exists() else None, "st_file_attributes", 0) & 1024:
            raise ValueError("symlink or reparse point refused")
    if not path.parent.is_dir() or not path.resolve().is_relative_to(root):
        raise ValueError("parent must exist within root")
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError("not a regular single-link file")
    return path


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def current(path):
    return read_bounded(path, MAX_FILE) if path.exists() else None


def utf8(data):
    if b"\x00" in data or len(data) > MAX_FILE:
        raise ValueError("binary or oversized text")
    return data.decode("utf-8")


def plan(root, manifest):
    if not isinstance(manifest, dict) or set(manifest) != {"version", "files"} or type(manifest["version"]) is not int or manifest["version"] != 1:
        raise ValueError("expected version 1 change manifest")
    files = manifest["files"]
    if not isinstance(files, list) or not 1 <= len(files) <= 16:
        raise ValueError("expected 1-16 files")
    entries, seen = [], set()
    for item in files:
        if not isinstance(item, dict) or set(item) != {"path", "before_sha256", "content"}:
            raise ValueError("expected path, before_sha256 and content")
        path = path_for(root, item["path"])
        key = str(path).casefold()
        if key in seen:
            raise ValueError("duplicate file")
        seen.add(key)
        before = current(path)
        expected = item["before_sha256"]
        if expected is not None and (not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected)):
            raise ValueError("invalid before SHA-256")
        if digest(before) != expected:
            raise ValueError("precondition failed: " + item["path"])
        if before is not None:
            utf8(before)
        if not isinstance(item["content"], str):
            raise ValueError("content must be UTF-8 text")
        after = item["content"].encode("utf-8")
        utf8(after)
        if before == after:
            raise ValueError("no-op edit")
        entries.append({"path": item["path"], "before": before.decode("utf-8") if before is not None else None,
                        "after": item["content"], "mode": stat.S_IMODE(path.stat().st_mode) if before is not None else 0o600})
    return entries


def content(entry, key):
    return entry[key].encode("utf-8") if entry[key] is not None else None


def report(entries):
    return [{"path": e["path"], "before_sha256": digest(content(e, "before")),
             "after_sha256": digest(content(e, "after"))} for e in entries]


def sync_directory(path):
    if os.name == "posix":
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def write_file(path, expected, data, mode):
    if current(path) != expected:
        raise ValueError("file changed since planning")
    if data is None:
        path.unlink()
        sync_directory(path.parent)
        return
    fd, tmp = tempfile.mkstemp(prefix=".sense-write-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.chmod(tmp, mode)
            os.fsync(handle.fileno())
        if current(path) != expected:
            raise ValueError("file changed before replacement")
        if expected is None:
            os.link(tmp, path)  # atomic creation, never overwrite a newly created file
        else:
            os.replace(tmp, path)
        sync_directory(path.parent)
    finally:
        Path(tmp).unlink(missing_ok=True)


@contextmanager
def journal(root):
    directory = root / ".sense"
    if directory.is_symlink() or getattr(directory.stat() if directory.exists() else None, "st_file_attributes", 0) & 1024:
        raise ValueError("unsafe journal directory")
    directory.mkdir(mode=0o700, exist_ok=True)
    db = directory / "changes.sqlite3"
    for suffix in ("", "-journal", "-wal", "-shm"):
        p = Path(str(db) + suffix)
        if p.is_symlink() or (p.exists() and (not p.is_file() or p.stat().st_nlink != 1)):
            raise ValueError("unsafe journal path")
    if not db.exists():
        try:
            fd = os.open(db, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
        except FileExistsError:
            pass
    connection = sqlite3.connect(db, timeout=10)
    try:
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("CREATE TABLE IF NOT EXISTS changes(id TEXT PRIMARY KEY, status TEXT NOT NULL, entries TEXT NOT NULL)")
        connection.commit()
        yield connection
    finally:
        connection.close()


def apply(root, manifest):
    entries = plan(root, manifest)
    identifier = uuid.uuid4().hex
    with journal(root) as db:
        # Commit recovery data *before* any filesystem writes.
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM changes WHERE status IN ('prepared', 'rolling_back')").fetchone():
            raise ValueError("recover the pending change before applying another")
        db.execute("INSERT INTO changes VALUES (?, 'prepared', ?)", (identifier, json.dumps(entries)))
        db.commit()
        try:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT status FROM changes WHERE id=?", (identifier,)).fetchone()[0] != "prepared":
                raise ValueError("change no longer prepared")
            for e in entries:
                if current(path_for(root, e["path"])) != content(e, "before"):
                    raise ValueError("precondition changed before apply")
            for e in entries:
                write_file(path_for(root, e["path"]), content(e, "before"), content(e, "after"), e["mode"])
            db.execute("UPDATE changes SET status='applied' WHERE id=?", (identifier,))
            db.commit()
        except (OSError, ValueError, sqlite3.Error):
            db.rollback()
            return {"id": identifier, "status": "recovery_required", "files": report(entries)}
    return {"id": identifier, "status": "applied", "files": report(entries)}


def rollback(root, identifier):
    with journal(root) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT status, entries FROM changes WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise ValueError("unknown change")
        status, encoded = row
        entries = json.loads(encoded)
        if status == "rolled_back":
            return {"id": identifier, "status": status}
        # Refuse the entire operation before modifying any divergent file.
        for e in entries:
            observed = current(path_for(root, e["path"]))
            if observed not in (content(e, "before"), content(e, "after")):
                return {"id": identifier, "status": "conflict", "path": e["path"]}
        # Persist rollback intent so an interruption also blocks fresh apply operations.
        db.execute("UPDATE changes SET status='rolling_back' WHERE id=?", (identifier,))
        db.commit()
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT status FROM changes WHERE id=?", (identifier,)).fetchone()[0] == "rolled_back":
            return {"id": identifier, "status": "rolled_back"}
        for e in entries:
            if current(path_for(root, e["path"])) not in (content(e, "before"), content(e, "after")):
                return {"id": identifier, "status": "conflict", "path": e["path"]}
        for e in reversed(entries):
            path = path_for(root, e["path"])
            if current(path) != content(e, "before"):
                write_file(path, content(e, "after"), content(e, "before"), e["mode"])
        db.execute("UPDATE changes SET status='rolled_back' WHERE id=?", (identifier,))
        db.commit()
    return {"id": identifier, "status": "rolled_back"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("preview", "apply", "rollback", "list"):
        p = sub.add_parser(name)
        p.add_argument("--root", default=".")
        if name in ("preview", "apply"):
            p.add_argument("--manifest", required=True)
        if name == "rollback":
            p.add_argument("id")
    args = parser.parse_args(argv)
    try:
        root = Path(args.root).resolve(strict=True)
        if not root.is_dir():
            raise ValueError("root must be a directory")
        if args.action in ("preview", "apply"):
            manifest = json.loads(read_bounded(Path(args.manifest), MAX_MANIFEST))
            result = {"status": "preview", "files": report(plan(root, manifest))} if args.action == "preview" else apply(root, manifest)
        elif args.action == "rollback":
            result = rollback(root, args.id)
        else:
            with journal(root) as db:
                result = {"status": "listed", "changes": [{"id": i, "status": s} for i, s in db.execute("SELECT id,status FROM changes ORDER BY rowid DESC LIMIT 100")]}
        print(json.dumps(result, indent=2))
        return int(result["status"] in ("conflict", "recovery_required"))
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}))
        return 1
