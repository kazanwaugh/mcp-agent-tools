import json

import httpx

from src.client.agent_loop import SAMPLE_PROMPT, demo_model, openai_model, request, run
from src.client.mcp_client import connect, discover

async def test_stdio_discovers_three_tools_and_schemas():
    async with connect("fixture") as session:
        tools = await discover(session)
    assert {t["function"]["name"] for t in tools} == {
        "query_database", "get_current_weather", "calculate_expression"
    }
    assert all(t["type"] == "function" and t["function"]["parameters"]["required"]
               for t in tools)

async def test_chained_workflow_and_tool_call_ids():
    async def verify_model(messages, tools):
        requested = [call["id"] for message in messages if message["role"] == "assistant"
                     for call in message["tool_calls"]]
        observed = [message["tool_call_id"] for message in messages if message["role"] == "tool"]
        assert requested == observed
        return await demo_model(messages, tools)

    async with connect("fixture") as session:
        result = await run(session, await discover(session), verify_model, SAMPLE_PROMPT)
    assert result["completed"] and result["turns"] == 3
    assert [row["tool"] for row in result["timeline"]] == [
        "query_database", "get_current_weather", "calculate_expression"
    ]
    assert "$20.13" in result["answer"]
    assert "offline fixture" in result["answer"]

async def test_turn_limit():
    async def repeat(messages, tools):
        return {"tool_calls": [request(f"call-{len(messages)}", "calculate_expression", expression="1+1")]}

    async with connect("fixture") as session:
        result = await run(session, await discover(session), repeat, SAMPLE_PROMPT, max_turns=2)
    assert result["completed"] is False
    assert len(result["timeline"]) == 2

async def test_web_console_sample_and_checks():
    from src.app import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        assert "Event Dispatch Console" in (await client.get("/")).text
        reply = await client.post("/api/run", json={"mode": "fixture", "prompt": SAMPLE_PROMPT})
        assert reply.json()["completed"]
        assert len(reply.json()["timeline"]) == 3
        stream = await client.post("/api/stream", json={"mode": "fixture", "prompt": SAMPLE_PROMPT})
        events = [json.loads(line) for line in stream.text.splitlines()]
        assert [event["event"] for event in events] == ["tool", "tool", "tool", "complete"]
        assert events[-1]["data"]["completed"]
        for kind in ("sql", "math"):
            check = await client.post(f"/api/check/{kind}")
            assert check.json()["rejected"] is True

async def test_openai_adapter_sends_function_schema_and_matching_response_id():
    call = request("mock-tool-1", "calculate_expression", expression="2+3")
    requests = []

    def respond(http_request):
        assert http_request.url.path == "/v1/chat/completions"
        payload = json.loads(http_request.content)
        requests.append(payload)
        if len(requests) == 1:
            assert all(tool["type"] == "function" and "parameters" in tool["function"]
                       for tool in payload["tools"])
            message = {"content": None, "tool_calls": [call]}
        else:
            assert payload["messages"][-2]["tool_calls"][0]["id"] == call["id"]
            observation = payload["messages"][-1]
            assert observation["role"] == "tool" and observation["tool_call_id"] == call["id"]
            assert json.loads(observation["content"]) == {"result": "5"}
            message = {"content": "The result is 5."}
        return httpx.Response(200, json={"choices": [{"message": message}]})

    model = openai_model("test-key", "gpt-4o-mini", httpx.MockTransport(respond))
    async with connect("fixture") as session:
        result = await run(session, await discover(session), model, "Calculate 2+3.")
    assert len(requests) == 2 and result["answer"] == "The result is 5."
