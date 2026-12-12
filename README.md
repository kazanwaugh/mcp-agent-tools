# Event Dispatch Console

An MCP-backed assistant for a fictional event-equipment rental operation. The
demo checks order 4601, looks up gear availability, checks Seattle weather,
and computes dispatch insurance. The SQLite database contains 30 fictional
customer, order, and inventory records.

## Architecture

The FastAPI host starts a local FastMCP child and speaks MCP over stdio.
Discovery and tool calls travel over MCP. In OpenAI mode, the host sends tool
schemas and tool observations to Chat Completions separately.

```mermaid
sequenceDiagram
    actor Operator
    participant Host as FastAPI host
    participant Model as Model
    participant MCP as MCP server
    Operator->>Host: Submit dispatch request
    Host->>MCP: Initialize and list tools over stdio
    MCP-->>Host: Tool names and input schemas
    Host->>Model: Prompt and function schemas
    loop Up to five model rounds
        Model-->>Host: Tool requests with call IDs
        Host->>MCP: Validate arguments and call tool
        MCP->>MCP: Execute bounded tool
        MCP-->>Host: Structured observation
        Host->>Model: Tool message with matching call ID
    end
    Model-->>Host: Final answer
    Host-->>Operator: Answer and tool timeline
```

## Run locally

Install `uv` and use Python 3.12. Then, in this directory:

```sh
uv sync --locked
uv run --locked uvicorn src.app:app --port 8502
```

Open http://localhost:8502. The Docker setup publishes this same local port.
To run the server alone, use
`uv run --locked python -m src.server.mcp_server`. It waits for an MCP client
on stdin, so the console command above is the usual entry point.

### Container option

```sh
docker compose up --build
```

The single container supervises the stdio MCP child from the web process.
It runs as a non-root user, and Compose mounts the root filesystem read-only.
The browser port is published to the local machine only.

### Modes

| Mode | Model output | Weather |
| --- | --- | --- |
| Offline demo | Fixed replay for order 4601 | Clearly labeled fictional record |
| Sample workflow with live weather | Same fixed replay | Live Open-Meteo lookup |
| OpenAI | Model-selected calls for your prompt | Live Open-Meteo lookup |

For custom prompts, copy `.env.example` to `.env`, add a working
`OPENAI_API_KEY`, and restart. Default model: `gpt-4o-mini`. API access and
quota are required. Open-Meteo requires outbound network access. Current
precipitation is an observation and cannot establish whether a shipment will
be delayed.

## Tools and boundaries

| Tool | Input | Boundary |
| --- | --- | --- |
| `query_database` | A single SELECT without a semicolon | SQLGlot parses the SQLite AST, then SQLite opens one fixed file in read-only mode. SQLite's statement authorizer allows selected table reads and functions only. Length, execution time, and rows are bounded. |
| `get_current_weather` | City, optionally followed by a region | Two fixed HTTPS endpoints, sanitized place names, validated numeric output, timeouts, and a clear rate-limit error. The request carries only city/coordinates. |
| `calculate_expression` | An arithmetic expression | Parses a Python expression into an AST, permits numeric literals and bounded arithmetic, and returns a decimal string. Calls, attributes, and other syntax are rejected. |

The host accepts only discovered tool names and validates arguments against
their JSON schemas. It caps tool requests at three per model response and five
rounds total. The tool results are untrusted data and return through matching
`tool_call_id` values. The child receives a limited environment. Tool failures
produce short errors without internal paths or tracebacks.

## Verify

```sh
uv run --locked pytest -v
# With the Compose service running, use another terminal:
docker compose exec dispatch /app/.venv/bin/python -m pytest -v
```

The workbench sends its checks through MCP without depending on model behavior.

| Check | Input | Expected result |
| --- | --- | --- |
| Stacked statements | `SELECT 1; SELECT 2` | Rejected before SQLite executes it |
| Unsupported math call | `max(2, 3)` | Rejected because calls are outside the allowed AST |
| Disallowed access | Attempt to read SQLite catalog metadata | SQLite authorizer rejects the read |
| Mutation policy | DDL and DML authorizer categories | All denied. A separate fixture test verifies read-only mode. |

See [ai_prompt_log.md](ai_prompt_log.md) for the prompt, prototype excerpt,
and before-and-after audit. See [the recording walkthrough](docs/recording.md)
for the order of actions and the Canvas submission fields.
