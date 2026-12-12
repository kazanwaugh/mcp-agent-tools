"""Connect to a local MCP child process and adapt discovery schemas."""
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]

@asynccontextmanager
async def connect(weather_mode: str = "live"):
    """Negotiate stdio using an allowlisted environment override."""
    settings = StdioServerParameters(
        command=sys.executable, args=["-m", "src.server.mcp_server"],
        cwd=ROOT, env={"WEATHER_MODE": weather_mode}
    )
    async with stdio_client(settings) as (reader, writer):
        async with ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=14)) as session:
            await session.initialize()
            yield session

async def discover(session: ClientSession) -> list[dict]:
    """Translate the MCP input schema to Chat Completions function tools."""
    tools = []
    cursor = None
    for _ in range(5):
        page = await session.list_tools(cursor=cursor)
        for tool in page.tools:
            tools.append({"type": "function", "function": {
                "name": tool.name, "description": tool.description or "", "parameters": tool.inputSchema,
            }})
        cursor = page.nextCursor
        if not cursor:
            return tools
    raise RuntimeError("Tool discovery exceeded its page limit.")
