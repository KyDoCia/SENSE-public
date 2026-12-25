"""Persistent, bounded local workflows. Model proposals never become executable commands."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import time
import uuid

from .creative import build
from .audit import verify_command
from .ecosystem import IntegrationError, ModelTarget, chat
from .preflight import preflight
from .team import select_role, prompt_for

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
 id TEXT PRIMARY KEY, task TEXT NOT NULL, config TEXT NOT NULL, stages TEXT NOT NULL,
 next_step INTEGER NOT NULL DEFAULT 0, results TEXT NOT NULL DEFAULT '{}',
 status TEXT NOT NULL DEFAULT 'pending', owner TEXT, error TEXT, updated REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS evidence (
 id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, task TEXT NOT NULL,
 stage TEXT NOT NULL, outcome TEXT NOT NULL, report TEXT NOT NULL,
 sha256 TEXT NOT NULL, recorded REAL NOT NULL
);
"""
MAX_RECORDS = 1000


def canonical(data):
    return json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def project_root(root):
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("project root must be a directory")
    return root


@contextmanager
def database(root, *, readonly=False):
    root = project_root(root)
    directory = root / ".sense"
    path = directory / "workflows.sqlite3"
    for p in (directory, path, Path(str(path)+"-journal"), Path(str(path)+"-wal"), Path(str(path)+"-shm")):
        if p.is_symlink():
            raise ValueError("refusing symlinked workflow storage")
    if readonly and not path.is_file():
        yield None
        return
    if not readonly:
        directory.mkdir(exist_ok=True, mode=0o700)
        if not path.exists():
            # Restrict permissions on Unix; Windows uses the local account ACL.
            import os
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
            except FileExistsError:
                pass
    conn = sqlite3.connect(path.as_uri()+"?mode=ro" if readonly else str(path), uri=readonly, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        if not readonly:
            conn.executescript(SCHEMA)
        yield conn
    finally:
        conn.close()


def describe(row, *, detailed=True):
    if row is None:
        raise ValueError("workflow not found")
    stages = json.loads(row["stages"])
    results = json.loads(row["results"])
    out = {"id": row["id"], "task": row["task"], "status": row["status"],
           "stages": stages, "next_stage": stages[row["next_step"]] if row["next_step"] < len(stages) else None,
           "completed_stages": stages[:row["next_step"]], "updated": row["updated"],
           "checkpoint_is_historical":True}
    if detailed:
        out.update(results=results, error=row["error"])
    return out


def status(root, run_id, *, detailed=True):
    with database(root, readonly=True) as conn:
        return describe(conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone() if conn else None,
                        detailed=detailed)


def create(root, task, *, manifest=None, source=None, output=None, spin=False, role="auto",
           target=None, review_target=None, max_tokens=512, max_triangles=100000, command=None, browser_manifest=None):
    selected = select_role(task, role)
    if sum(bool(x) for x in (manifest,source,command,browser_manifest)) != 1 or (source and not output) or (not source and (output or spin)):
        raise ValueError("choose preflight, browser, creative, or explicit verification command")
    if command and (not isinstance(command,(list,tuple)) or len(command)>100 or any(not isinstance(x,str) or not x or "\x00" in x for x in command) or sum(map(len,command))>8000):
        raise ValueError("invalid verification argv")
    if review_target and not target:
        raise ValueError("review target requires a primary target")
    for value in (target, review_target):
        if value:
            ModelTarget.parse(value)
    if type(max_tokens) is not int or not 1 <= max_tokens <= 4096:
        raise ValueError("invalid model budget")
    if type(max_triangles) is not int or not 1 <= max_triangles <= 100_000_000:
        raise ValueError("invalid triangle budget")
    config = dict(manifest=manifest, source=source, output=output, spin=spin, role=selected,
                  target=target, review_target=review_target, max_tokens=max_tokens, max_triangles=max_triangles, command=list(command) if command else None, browser_manifest=browser_manifest)
    stages = ["plan"] + (["proposal", "review"] if target else []) + (["build"] if source else []) + ["verify"]
    run_id = uuid.uuid4().hex
    with database(root) as conn, conn:
        conn.execute("INSERT INTO runs(id,task,config,stages,updated) VALUES(?,?,?,?,?)",
                     (run_id, task, canonical(config), canonical(stages), time.time()))
    return run_id


def record(conn, row, stage, outcome, report):
    # Store observed tool evidence only, not model-generated lessons or arbitrary claims.
    raw = canonical(report)
    conn.execute("INSERT INTO evidence(run_id,task,stage,outcome,report,sha256,recorded) VALUES(?,?,?,?,?,?,?)",
                 (row["id"], row["task"], stage, outcome, raw,
                  hashlib.sha256(raw.encode()).hexdigest(), time.time()))


def recall(root, query, limit=10):
    if not isinstance(query, str) or not query.strip() or len(query) > 2000 or type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("invalid memory query or limit")
    words = set(re.findall(r"[\w-]+", query.casefold()))
    with database(root, readonly=True) as conn:
        rows = conn.execute("SELECT id,task,outcome,substr(report,1,12000) AS sample FROM evidence ORDER BY id DESC LIMIT ?", (MAX_RECORDS,)).fetchall() if conn else []
        ranked = []
        for row in rows:
            score = len(words & set(re.findall(r"[\w-]+", (row["task"]+" "+row["outcome"]+" "+row["sample"]).casefold())))
            if score:
                ranked.append((score,row["id"]))
        ranked.sort(key=lambda x:(-x[0],-x[1]))
        found = []
        # Retrieve full reports only for the selected matches; never forward model outputs.
        for _, eid in ranked[:limit]:
            row = conn.execute("SELECT * FROM evidence WHERE id=?", (eid,)).fetchone()
            report = json.loads(row["report"])
            found.append({"id":row["id"], "run_id":row["run_id"], "task":row["task"],
                "stage":row["stage"], "outcome":row["outcome"], "recorded":row["recorded"],
                "summary":report.get("summary"), "report_sha256":row["sha256"],
                "digest_matches":hashlib.sha256(row["report"].encode()).hexdigest()==row["sha256"],
                "historical_only":True})
    return {"matches":found, "searched_latest_records":len(rows), "current_state_verified":False}


def evidence(root, evidence_id):
    with database(root, readonly=True) as conn:
        row = conn.execute("SELECT * FROM evidence WHERE id=?", (evidence_id,)).fetchone() if conn else None
    if row is None:
        raise ValueError("evidence not found")
    return {"id":row["id"],"run_id":row["run_id"],"task":row["task"],"outcome":row["outcome"],
            "recorded":row["recorded"],"report":json.loads(row["report"]),"report_sha256":row["sha256"],
            "digest_matches":hashlib.sha256(row["report"].encode()).hexdigest()==row["sha256"],"historical_only":True}


def _stage(root, row, stage, config, results, *, allow_blender, allow_model, allow_gateway, share_memory):
    if stage == "plan":
        return {"role":config["role"], "recipe":"creative" if config["source"] else ("command" if config.get("command") else ("browser" if config.get("browser_manifest") else "preflight")),
                "model_response_authority":False, "memory":recall(root,row["task"][:2000],5) if row["task"][:2000].strip() else {"matches":[]}}
    if stage in ("proposal","review"):
        target = ModelTarget.parse((config["review_target"] or config["target"]) if stage=="review" else config["target"])
        role = "review" if stage=="review" else config["role"]
        memory = canonical(results["plan"]["memory"]) if share_memory else ""
        prompt = prompt_for(role, row["task"], proposal=results.get("proposal",{}).get("text",""), memory=memory)
        answer = chat([target], prompt, allow_gateway=allow_gateway,
                      max_tokens=config["max_tokens"], timeout=60)
        return {**answer, "text":answer["text"][:12000], "verified":False}
    if stage == "build":
        return build(root, config["source"], config["output"], spin=config["spin"], max_triangles=config["max_triangles"])
    if stage == "verify":
        if config.get("browser_manifest"):
            from .browser import check
            from .changes import path_for
            from .preflight import read_bounded
            manifest = json.loads(read_bounded(path_for(root, config["browser_manifest"]), 128 * 1024))
            result = check(root, manifest)
            passed = result["status"] == "passed"
            return {"passed": passed, "total_warnings": 0, "summary": {"passed": int(passed), "failed": int(not passed), "skipped": 0},
                    "kind": "browser_runtime", "verification": result}
        if config.get("command"):
            result=verify_command(root,config["command"])
            passed=result["status"]=="passed"
            return {"passed":passed,"total_warnings":0,"summary":{"passed":int(passed),"failed":int(not passed),"skipped":0},
                    "kind":"explicit_trusted_command","verification":result}
        # Recheck generated artifact scope independently of the earlier build report.
        if config["source"]:
            from .preflight import local_path
            destination = local_path(root, root, config["output"])
            if destination is None or not destination.is_dir():
                raise ValueError("creative delivery directory missing")
            from .creative import digest
            for name, observed in results["build"]["artifacts"].items():
                if name not in {"scene.blend", "model.glb", "sense.preflight.json"}:
                    raise ValueError("unexpected artifact in checkpoint")
                p = local_path(destination, destination, name)
                if p is None or not p.is_file() or p.stat().st_size != observed["bytes"] or digest(p) != observed["sha256"]:
                    raise ValueError("creative artifact changed since build; start a new workflow")
            return preflight(destination, "sense.preflight.json", allow_blender=allow_blender)
        return preflight(root, config["manifest"], allow_blender=allow_blender)
    raise ValueError("unknown workflow stage")


def resume(root, run_id, *, allow_blender=False, allow_model=False, allow_gateway=False, recover=False, share_memory=False, allow_command=False, allow_browser=False):
    root = project_root(root)
    owner = uuid.uuid4().hex
    with database(root) as conn:
        # Exclusive claim across independent processes; do not hold SQLite locks while tools run.
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None:
            raise ValueError("workflow not found")
        if row["status"]=="passed":
            conn.rollback()
            return describe(row)
        if row["status"]=="running" and not recover:
            raise ValueError("workflow already running; recover only after confirming old worker stopped")
        config = json.loads(row["config"])
        stages = json.loads(row["stages"])
        remaining = stages[row["next_step"]:]
        if any(s in remaining for s in ("proposal","review")):
            if not allow_model:
                raise PermissionError("explicit --allow-model required to invoke model")
            targets = [ModelTarget.parse(t) for t in (config["target"],config["review_target"]) if t]
            if not allow_gateway and any(t.provider!="ollama" for t in targets):
                raise PermissionError("explicit --allow-gateway required")
        if config.get("browser_manifest") and "verify" in remaining and not allow_browser:
            raise PermissionError("explicit --allow-browser required for browser verification")
        if config.get("command") and "verify" in remaining and not allow_command:
            raise PermissionError("explicit --allow-command required for trusted verification")
        if config["source"] and not allow_blender:
            raise PermissionError("explicit --allow-blender required for creative workflow")
        conn.execute("UPDATE runs SET status='running',owner=?,error=NULL,updated=? WHERE id=?",(owner,time.time(),run_id))
        conn.commit()
        results = json.loads(row["results"])
        for index in range(row["next_step"], len(stages)):
            stage = stages[index]
            try:
                result = _stage(root,row,stage,config,results,allow_blender=allow_blender,allow_model=allow_model,allow_gateway=allow_gateway,share_memory=share_memory)
                failed = stage=="verify" and (not result["passed"] or result["total_warnings"]!=0)
                results[stage] = result
                # Atomically commit the checkpoint and its observed test evidence.
                with conn:
                    update = conn.execute("UPDATE runs SET next_step=?,results=?,status=?,owner=?,error=?,updated=? WHERE id=? AND owner=?",
                        (index if failed else index+1,canonical(results),"failed" if failed else ("passed" if index+1==len(stages) else "running"),
                         None if failed or index+1==len(stages) else owner,"verification gate failed" if failed else None,time.time(),run_id,owner))
                    if update.rowcount!=1:
                        raise RuntimeError("workflow ownership changed")
                    if stage=="verify":
                        record(conn,row,stage,"failed" if failed else "passed",result)
                if failed:
                    break
            except Exception as exc:
                with conn:
                    conn.execute("UPDATE runs SET status='failed',owner=NULL,error=?,updated=? WHERE id=? AND owner=?",
                                 (f"{type(exc).__name__}: {str(exc)[:500]}",time.time(),run_id,owner))
                break
        return describe(conn.execute("SELECT * FROM runs WHERE id=?",(run_id,)).fetchone())


def main(argv=None):
    parser = argparse.ArgumentParser(prog="sense workflow",description=__doc__)
    sub = parser.add_subparsers(dest="command",required=True)
    start = sub.add_parser("start")
    start.add_argument("task")
    recipe = start.add_mutually_exclusive_group(required=True)
    recipe.add_argument("--manifest")
    recipe.add_argument("--source")
    recipe.add_argument("--browser-manifest")
    recipe.add_argument("--verify-command",nargs=argparse.REMAINDER,help="explicit trusted argv; must be last")
    start.add_argument("--output")
    start.add_argument("--spin",action="store_true")
    start.add_argument("--role",default="auto")
    start.add_argument("--target")
    start.add_argument("--review-target")
    start.add_argument("--max-tokens",type=int,default=512)
    start.add_argument("--max-triangles",type=int,default=100000)
    cont = sub.add_parser("resume")
    cont.add_argument("id")
    cont.add_argument("--recover",action="store_true",help="only if the previous worker has stopped")
    show = sub.add_parser("status")
    show.add_argument("id")
    memory = sub.add_parser("memory")
    memory.add_argument("query")
    memory.add_argument("--limit",type=int,default=10)
    item = sub.add_parser("evidence")
    item.add_argument("id",type=int)
    for p in (start,cont,show,memory,item):
        p.add_argument("--root",default=".")
    for p in (start,cont):
        p.add_argument("--allow-blender",action="store_true")
        p.add_argument("--allow-model",action="store_true")
        p.add_argument("--allow-browser",action="store_true",help="authorize trusted website execution")
        p.add_argument("--allow-command",action="store_true",help="authorize explicit verification command, not a sandbox")
        p.add_argument("--allow-gateway",action="store_true")
        p.add_argument("--share-memory",action="store_true",help="explicitly forward historical evidence summaries to configured model")
    args = parser.parse_args(argv)
    try:
        if args.command=="memory":
            result = recall(args.root,args.query,args.limit)
        elif args.command=="evidence":
            result = evidence(args.root,args.id)
        elif args.command=="status":
            result = status(args.root,args.id)
        else:
            if args.command=="start":
                # Check authorization before creating a run that may invoke tools.
                if args.browser_manifest and not args.allow_browser:
                    raise PermissionError("browser workflow requires --allow-browser")
                if args.verify_command and not args.allow_command:
                    raise PermissionError("verification command requires --allow-command")
                if args.source and not args.allow_blender:
                    raise PermissionError("creative workflow requires --allow-blender")
                if args.target and not args.allow_model:
                    raise PermissionError("model workflow requires --allow-model")
                if not args.allow_gateway and any(ModelTarget.parse(t).provider!="ollama" for t in (args.target,args.review_target) if t):
                    raise PermissionError("gateway requires --allow-gateway")
                run_id=create(args.root,args.task,manifest=args.manifest,source=args.source,output=args.output,spin=args.spin,
                              role=args.role,target=args.target,review_target=args.review_target,max_tokens=args.max_tokens,max_triangles=args.max_triangles,command=args.verify_command,browser_manifest=args.browser_manifest)
            else:
                run_id=args.id
            result=resume(args.root,run_id,allow_blender=args.allow_blender,allow_model=args.allow_model,
                          allow_gateway=args.allow_gateway,recover=getattr(args,"recover",False),share_memory=args.share_memory,allow_command=args.allow_command,allow_browser=args.allow_browser)
        print(json.dumps(result,ensure_ascii=True,indent=2))
        return 0 if result.get("status") not in ("failed","running") else 2
    except (ValueError,OSError,sqlite3.Error,IntegrationError) as exc:
        print(f"SENSE: {exc}",file=sys.stderr)
        return 1
