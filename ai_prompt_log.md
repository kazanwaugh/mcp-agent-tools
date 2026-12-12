# AI prompt and verification log

## Initial prompt

Draft a Python MCP dispatch assistant for a fictional live-event equipment
vendor. Expose a read-only SQLite lookup, current city weather, and a
deterministic arithmetic tool. Use FastMCP over stdio. Translate discovered MCP
schemas into OpenAI Chat Completions function tools and return each observation
to the model. Add a strict turn limit, a web console, and automated tests.

The [prototype excerpt](audit/initial_draft.py.txt) is a compact review
artifact for the host design. It is excluded from the running application.

## Finding 1 — Incompatible tool schema

The draft put the tool properties directly below `type`. The Chat Completions
API expects them inside `function`.

```diff
- {"type": "function", "name": tool.name,
-  "description": tool.description, "parameters": tool.inputSchema}
+ {"type": "function", "function": {
+     "name": tool.name, "description": tool.description or "",
+     "parameters": tool.inputSchema}}
```

See `src/client/mcp_client.py`. Discovery tests connect to the actual child
process and assert that each function includes its discovered schema.

## Finding 2 — Missing result correlation

The draft tool response carried no ID. With SQL and weather requested in a
single turn, their observations could not be unambiguously matched to the
model's requests.

```diff
- return {"role": "tool", "content": result}
+ return {"role": "tool", "content": json.dumps(content, ensure_ascii=True),
+         "tool_call_id": call_id}
```

See `src/client/agent_loop.py`. The client preserves the assistant tool-call
message and sends one observation per call. The chained test compares the ordered
request and result IDs at every model round. A separate test checks that the
loop stops at its configured turn limit.

## Tool boundary checks

SQL syntax validation is enforced before execution and backed by the SQLite
authorizer and a read-only connection. The mathematical evaluator only
interprets explicitly allowed AST node shapes. The workbench demonstrates
these controls using harmless inputs that still exercise each rejection path.

## Integration finding — MCP result format

The first integration run exposed an additional compatibility issue. A
successful invocation returned one MCP text block containing a JSON object.
The host initially read only the structured-content field and stopped after
two model rounds because it interpreted the valid SQL observation as missing.
The dispatcher now checks structured content first and accepts a bounded JSON
object in a single text block as a fallback. The chained and streaming tests
verify three tool calls and the final insurance result.
