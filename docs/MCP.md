# SENSE MCP (local stdio)

SENSE exposes a small dependency-free JSON-RPC stdio server implementing the
2025-11-25, 2025-06-18, 2025-03-26 and 2024-11-05 MCP protocol family.
It supports initialization, tool discovery, tool calls and ping; no HTTP,
resource subscriptions, sampling or arbitrary shell execution. It does not
claim compatibility with every MCP revision or editor. Tested using the
official Python MCP SDK 1.29.0 over live subprocess stdio.

Install SENSE with python -m pip install . and use a trusted absolute project
directory. The server does not read arbitrary paths supplied by a tool caller.
The operator may explicitly enable the selected project manifest preflight
and historical memory using startup arguments.

## Codex (CLI or IDE extension)

In your Codex config.toml, substitute the real installed executable and
absolute project paths:

    [mcp_servers.sense]
    command = "sense"
    args = ["mcp", "--root", "C:/Projects/my-project", "--manifest", "sense.preflight.json"]

Or use the CLI:

    codex mcp add sense -- sense mcp --root C:/Projects/my-project

## Claude Code

    claude mcp add --transport stdio sense -- sense mcp --root C:/Projects/my-project

For the project MCP JSON format:

    {
      "mcpServers": {
        "sense": {
          "command": "sense",
          "args": ["mcp", "--root", "C:/Projects/my-project"]
        }
      }
    }

## VS Code native MCP configuration

In the editor's MCP configuration (choose your intended workspace via
MCP: Add Server), a stdio server entry is:

    {
      "servers": {
        "sense": {
          "type": "stdio",
          "command": "sense",
          "args": ["mcp", "--root", "C:/Projects/my-project"]
        }
      }
    }

Use an absolute executable path if the editor cannot find sense on PATH.
No configuration is modified automatically. Do not commit personal paths,
memory or secrets. Client setup examples are based on vendor documentation;
the actual Codex, Claude Code and VS Code clients were not live-tested:
- https://developers.openai.com/learn/docs-mcp
- https://code.claude.com/docs/en/mcp
- https://code.visualstudio.com/docs/agents/reference/mcp-configuration

## Available tools

| Tool | Enabled when | Behavior |
|---|---|---|
| sense_agents | Default | Read bundled profiles |
| sense_plan | Default | Route explicit task and produce prompt, offline |
| sense_preflight | --manifest RELATIVE_PATH | Native read-only checks of that trusted manifest; Blender disabled |
| sense_memory_search | --expose-memory | Retrieve historical evidence summary and task |
| sense_workflow_status | --expose-memory | Read workflow checkpoint summary, without draft contents |

Only start memory-enabled servers for clients permitted to see the project
task/evidence metadata. The client may send tool results to its provider.
Read-only means no explicit modifications by SENSE tools, not an OS isolation
boundary; use trusted projects and review configuration. Model execution,
creative building and workflow resume are deliberately explicit CLI actions,
not accessible through the MCP server.

## Test with official SDK

    python -m pip install "mcp==1.29.0"
    python scripts/test_mcp_client.py

This launches the actual server subprocess, negotiates the 2025-11-25
protocol, discovers five tools, calls the planner, preflight and historical
memory. The core package itself requires no MCP SDK or additional dependencies.

Protocol reference:
https://modelcontextprotocol.io/specification/2025-11-25/server/tools
https://modelcontextprotocol.io/specification/2025-06-18/basic/transports
