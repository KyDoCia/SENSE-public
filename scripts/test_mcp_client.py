"""Optional real stdio interoperability smoke test using the official Python MCP SDK."""
import asyncio
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

REPO = Path(__file__).resolve().parents[1]


async def check(root):
    server = StdioServerParameters(command=sys.executable,
        args=["-m","sense_core.cli","mcp","--root",str(root),"--manifest","sense.preflight.json","--expose-memory"],
        cwd=str(REPO))
    async with stdio_client(server) as (read,write):
        async with ClientSession(read,write) as session:
            init = await session.initialize()
            names={t.name for t in (await session.list_tools()).tools}
            assert names=={"sense_agents","sense_plan","sense_preflight","sense_memory_search","sense_workflow_status"}
            plan=await session.call_tool("sense_plan",{"task":"Blender mesh","review":True})
            assert not plan.isError
            assert json.loads(plan.content[0].text)["stages"]==["creative","review"]
            evidence=await session.call_tool("sense_preflight",{})
            assert not evidence.isError
            assert json.loads(evidence.content[0].text)["passed"]
            memory=await session.call_tool("sense_memory_search",{"query":"website"})
            assert not memory.isError
            assert json.loads(memory.content[0].text)["matches"][0]["outcome"]=="passed"
            print(json.dumps({"protocol":init.protocolVersion,"tools":sorted(names),"passed":True}))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)/"fixture"
        subprocess.run([sys.executable,str(REPO/"examples/creative-preflight/build_demo.py"),"--out",str(root)],check=True)
        subprocess.run([sys.executable,"-m","sense_core.cli","workflow","start","website fixture",
                        "--root",str(root),"--manifest","sense.preflight.json"],cwd=REPO,check=True,stdout=subprocess.DEVNULL)
        asyncio.run(asyncio.wait_for(check(root),timeout=30))

if __name__=="__main__":
    main()
