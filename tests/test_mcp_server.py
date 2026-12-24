import io
import json
from pathlib import Path
import tempfile
import unittest
from sense_core.mcp_server import Server, serve

class MCPTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.server=Server(self.root)

    def req(self, method, params=None, id=1):
        return self.server.handle({"jsonrpc":"2.0","id":id,"method":method,"params":params or {}})

    def init(self):
        r=self.req("initialize",{"protocolVersion":"2025-11-25"})
        self.assertEqual(r["result"]["protocolVersion"],"2025-11-25")

    def test_initialize_discover_use(self):
        self.assertEqual(self.req("tools/list")["error"]["code"],-32000)
        self.init()
        names={t["name"] for t in self.req("tools/list")["result"]["tools"]}
        self.assertEqual(names,{"sense_agents","sense_plan"})
        r=self.req("tools/call",{"name":"sense_plan","arguments":{"task":"Blender","review":True}})
        p=json.loads(r["result"]["content"][0]["text"])
        self.assertEqual(p["stages"],["creative","review"])

    def test_tool_arguments_and_unadvertised_tools(self):
        self.init()
        for name,args in [("sense_plan",{"task":"x","review":"yes"}),
                          ("sense_agents",{"root":"../outside"}),
                          ("sense_memory_search",{"query":"private"}),
                          ("shell",{"command":"anything"})]:
            self.assertTrue(self.req("tools/call",{"name":name,"arguments":args})["result"]["isError"])

    def test_protocol_invalid_and_notification(self):
        self.assertIsNone(self.server.handle({"jsonrpc":"2.0","method":"notifications/initialized"}))
        self.assertEqual(self.server.handle([])["error"]["code"],-32600)
        self.init()
        self.assertEqual(self.req("unknown")["error"]["code"],-32601)

    def test_stdio_framing_and_recovery(self):
        records=[b"bad json\n",b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}\n',
                 b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n',
                 b'{"jsonrpc":"2.0","id":2,"method":"ping"}\n']
        output=io.BytesIO()
        serve(self.server,io.BytesIO(b"".join(records)),output)
        responses=[json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(len(responses),3)
        self.assertEqual(responses[0]["error"]["code"],-32700)
        self.assertEqual(responses[2]["result"],{})

    def test_opt_in_memory_read_only_missing(self):
        self.server=Server(self.root,expose_memory=True)
        self.init()
        r=self.req("tools/call",{"name":"sense_memory_search","arguments":{"query":"test"}})
        self.assertFalse(r["result"]["isError"])
        self.assertFalse((self.root/".sense").exists())

if __name__=="__main__":
    unittest.main()
