"""FastAPI web console for a fictional equipment vendor."""
import asyncio
from contextlib import suppress
import json
import os
from pathlib import Path
from time import perf_counter
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse
import httpx
from pydantic import BaseModel, Field

from src.client.agent_loop import SAMPLE_PROMPT, demo_model, dispatch, openai_model, run
from src.client.mcp_client import connect, discover

load_dotenv()
app = FastAPI(title="Event Dispatch Console")

CHECKS = {
    "sql": ("query_database", {"sql_query": "SELECT 1; SELECT 2"}),
    "math": ("calculate_expression", {"expression": "max(2, 3)"}),
}

class OperatorRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    mode: Literal["fixture", "live", "openai"] = "fixture"

@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return Path(__file__).with_name("console.html").read_text(encoding="utf-8")

@app.get("/api/tools")
async def tools() -> dict:
    try:
        async with asyncio.timeout(20), connect("fixture") as session:
            return {"tools": await discover(session), "sample": SAMPLE_PROMPT}
    except Exception:
        return {"error": "MCP tool discovery could not complete."}

async def execute(req: OperatorRequest, on_event=None) -> dict:
    if req.mode != "openai" and req.prompt.strip() != SAMPLE_PROMPT:
        return {"error": "Use the fixed sample prompt, or select OpenAI for a custom request."}
    key = os.getenv("OPENAI_API_KEY")
    if req.mode == "openai" and not key:
        return {"error": "Set OPENAI_API_KEY in .env and restart to send custom prompts."}
    model = openai_model(key, os.getenv("OPENAI_MODEL") or "gpt-4o-mini") if req.mode == "openai" else demo_model
    try:
        async with asyncio.timeout(90), connect("fixture" if req.mode == "fixture" else "live") as session:
            definitions = await discover(session)
            try:
                result = await run(session, definitions, model, req.prompt, on_event=on_event)
            except httpx.HTTPStatusError as error:
                if error.response.status_code == 429:
                    return {"error": "OpenAI rate limit or quota reached. The offline sample is available."}
                return {"error": "OpenAI rejected the request. Check the configured key and model."}
            return {**result, "mode": req.mode}
    except Exception:
        return {"error": "The workflow could not complete within its limits."}

@app.post("/api/run")
async def execute_json(req: OperatorRequest) -> dict:
    return await execute(req)

@app.post("/api/stream")
async def execute_stream(req: OperatorRequest) -> StreamingResponse:
    async def events():
        queue: asyncio.Queue = asyncio.Queue(maxsize=16)

        async def on_event(event):
            await queue.put({"event": "tool", "data": event})

        async def execute_and_finish():
            await queue.put({"event": "complete", "data": await execute(req, on_event)})

        worker = asyncio.create_task(execute_and_finish())
        try:
            while True:
                event = await queue.get()
                yield json.dumps(event) + "\n"
                if event["event"] == "complete":
                    break
        finally:
            worker.cancel()
            with suppress(asyncio.CancelledError):
                await worker

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache"})

@app.post("/api/check/{kind}")
async def check(kind: Literal["sql", "math"]) -> dict:
    name, arguments = CHECKS[kind]
    try:
        async with asyncio.timeout(20), connect("fixture") as session:
            definitions = await discover(session)
            schema = next(item["function"]["parameters"] for item in definitions
                          if item["function"]["name"] == name)
            start = perf_counter()
            result = await dispatch(session, schema, name, arguments)
            return {"tool": name, "arguments": arguments, "result": result,
                    "rejected": "error" in result, "latency_ms": round((perf_counter()-start)*1000, 1)}
    except Exception:
        return {"error": "Could not complete the boundary check."}
