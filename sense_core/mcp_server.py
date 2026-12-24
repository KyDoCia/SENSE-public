"""Small stdio MCP server for the 2025 protocol family; read-only, no model execution."""
from __future__ import annotations

import argparse
import json
import sys

from .preflight import preflight, entry_path
from .team import registry, plan, ROLES
from .workflow import project_root, recall, status

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
MAX_MESSAGE = 128_000
MAX_RESULT = 512_000


def tool(name, description, properties=None, required=()):
    return {"name": name, "description": description,
            "inputSchema": {"type":"object","properties":properties or {},"required":list(required),"additionalProperties":False},
            "annotations": {"readOnlyHint":True,"destructiveHint":False,"openWorldHint":False}}


def string(maxlen):
    return {"type":"string","minLength":1,"maxLength":maxlen}


class Server:
    def __init__(self, root, *, manifest=None, expose_memory=False):
        self.root = project_root(root)
        if manifest:
            entry_path(self.root, manifest)
        self.manifest = manifest
        self.expose_memory = expose_memory
        self.initialized = False
        self.tools = {
            "sense_agents": tool("sense_agents","List SENSE specialist profiles and capabilities."),
            "sense_plan": tool("sense_plan","Route an explicit task and return a specialist prompt; no model call.",
                {"task":string(4000),"role":{"type":"string","enum":["auto",*ROLES]},"review":{"type":"boolean"}},("task",))}
        if manifest:
            self.tools["sense_preflight"] = tool("sense_preflight","Inspect the operator-selected manifest locally; Blender is disabled.")
        if expose_memory:
            self.tools["sense_memory_search"] = tool("sense_memory_search","Search historical local tool evidence; not current verification.",
                {"query":string(2000),"limit":{"type":"integer","minimum":1,"maximum":20}},("query",))
            self.tools["sense_workflow_status"] = tool("sense_workflow_status","Read a local workflow checkpoint summary; no proposal contents.",
                {"id":string(32)},("id",))

    def call(self, name, args):
        if not isinstance(name,str) or name not in self.tools:
            raise ValueError("unknown tool")
        schema = self.tools[name]["inputSchema"]
        if not isinstance(args,dict) or set(args)-schema["properties"].keys() or not set(schema["required"])<=args.keys():
            raise ValueError("invalid tool arguments")
        for key,value in args.items():
            spec=schema["properties"][key]
            if spec["type"]=="string" and (not isinstance(value,str) or not value or len(value)>spec.get("maxLength",4096) or ("enum" in spec and value not in spec["enum"])):
                raise ValueError("invalid string argument")
            if spec["type"]=="integer" and (type(value) is not int or not spec["minimum"]<=value<=spec["maximum"]):
                raise ValueError("invalid integer argument")
            if spec["type"]=="boolean" and type(value) is not bool:
                raise ValueError("invalid boolean argument")
        if name=="sense_agents":
            return {"agents":list(registry().values())}
        if name=="sense_plan":
            return plan(args["task"],args.get("role","auto"),args.get("review",False))
        if name=="sense_preflight":
            return preflight(self.root,self.manifest,allow_blender=False)
        if name=="sense_memory_search":
            return recall(self.root,args["query"],args.get("limit",10))
        if name=="sense_workflow_status":
            return status(self.root,args["id"],detailed=False)
        raise ValueError("unknown tool")

    def handle(self, message):
        def reply(result):
            return {"jsonrpc":"2.0","id":request_id,"result":result}
        def error(code, msg):
            return {"jsonrpc":"2.0","id":request_id,"error":{"code":code,"message":msg}}
        request_id = message.get("id") if isinstance(message,dict) else None
        if not isinstance(message,dict) or message.get("jsonrpc")!="2.0" or not isinstance(message.get("method"),str):
            request_id=None
            return error(-32600,"Invalid Request")
        if "id" in message and (type(request_id) not in (int,str)):
            request_id=None
            return error(-32600,"Invalid request id")
        method=message["method"]
        if "id" not in message:
            # Notifications have no response. No tool invocation is ever accepted as a notification.
            return None
        params=message.get("params",{})
        if not isinstance(params,dict):
            return error(-32602,"Invalid params")
        if method=="initialize":
            version=params.get("protocolVersion")
            if not isinstance(version,str):
                return error(-32602,"protocolVersion required")
            self.initialized=True
            return reply({"protocolVersion":version if version in VERSIONS else VERSIONS[0],
                          "capabilities":{"tools":{"listChanged":False}},
                          "serverInfo":{"name":"sense","version":"0.1.0"},
                          "instructions":"Local read-only tools. Plans and historical evidence are not verified implementations."})
        if method=="ping":
            return reply({})
        if not self.initialized:
            return error(-32000,"Initialize first")
        if method=="tools/list":
            return reply({"tools":list(self.tools.values())})
        if method=="tools/call":
            try:
                result=self.call(params.get("name"),params.get("arguments",{}))
                content=json.dumps(result,ensure_ascii=True,allow_nan=False)
                if len(content)>MAX_RESULT:
                    raise ValueError("tool response exceeds limit")
                return reply({"content":[{"type":"text","text":content}],"isError":False})
            except Exception as exc:
                # Deliberately avoid returning local absolute paths or private exception data.
                return reply({"content":[{"type":"text","text":f"Tool failed: {type(exc).__name__}"}],"isError":True})
        return error(-32601,"Method not found")


def serve(server, reader, writer):
    while True:
        line=reader.readline(MAX_MESSAGE+1)
        if not line:
            return
        if len(line)>MAX_MESSAGE:
            while line and not line.endswith(b"\n"):
                line=reader.readline(MAX_MESSAGE+1)
            response={"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Message exceeds limit"}}
        else:
            try:
                response=server.handle(json.loads(line.decode("utf-8")))
            except (ValueError,UnicodeError,RecursionError):
                response={"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Parse error"}}
        if response is not None:
            writer.write((json.dumps(response,ensure_ascii=True,allow_nan=False)+"\n").encode("utf-8"))
            writer.flush()


def main(argv=None):
    parser=argparse.ArgumentParser(prog="sense mcp",description=__doc__)
    parser.add_argument("--root",required=True,help="trusted project directory")
    parser.add_argument("--manifest",help="operator-selected manifest; enable native preflight")
    parser.add_argument("--expose-memory",action="store_true",help="allow clients to read historical project task/evidence summaries")
    args=parser.parse_args(argv)
    try:
        serve(Server(args.root,manifest=args.manifest,expose_memory=args.expose_memory),sys.stdin.buffer,sys.stdout.buffer)
        return 0
    except (ValueError,OSError) as exc:
        print(f"SENSE MCP: {exc}",file=sys.stderr)
        return 1
