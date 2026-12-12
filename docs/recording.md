# AD331 Week 7 recording walkthrough

Use a **5:00–7:00** recording and keep your webcam visible throughout. Your
previous instructor exception may still apply, but this assignment explicitly
lists a timing penalty, so aim for about 6 minutes.

| Time | Open and point to | Say and do |
| --- | --- | --- |
| 0:00–1:00 | README architecture diagram and VS Code project tree | “This is my Event Dispatch Console. The web app is the host. It starts a separate MCP server process and talks to it using standard input and output, or stdio. The server exposes three tools. The client discovers them when it connects.” |
| 1:00–2:25 | `ai_prompt_log.md`, then `mcp_client.py` and `agent_loop.py` | “The first issue was the tool format. Chat Completions needs the name and argument schema inside the function object. The second issue was the message ID. When the model asks for two tools, each response has to come back with the right ID. I also limit how many times the model can ask for tools.” |
| 2:25–4:00 | Browser. Select an execution mode. Click **Use sample prompt**, then **Run workflow**. Expand each timeline item. | “This checks inventory, weather, and the insurance amount for a rental order. Here are the arguments and real tool responses. The math call uses the value from the SQL result.” Say whether you used the OpenAI model or the offline replay. |
| 4:00–5:25 | Click **Reject stacked SQL**, then **Reject a math function call**. Point to each error. | “The SQL tool allows one SELECT and opens the database read-only. This input asks for two statements and is rejected. The math tool reads an expression as a syntax tree. It accepts arithmetic and blocks function calls. The app stays available after both checks.” |
| 5:25–6:05 | Second Terminal tab in this project | **Run** `docker compose exec dispatch /app/.venv/bin/python -m pytest -v` while recording. Point to the passing result. |

## Canvas submission draft

Paste the Markdown requested in Canvas. The handout's submission heading says
**Week 5** although the Canvas module is **Week 7**. The draft below uses the
assignment's actual title.

```markdown
### Autonomous Tool Calling & MCP Server Integration

* **Student Name:** Kazan Waugh
* **GitHub Repository URL:** [repository URL]
* **Live Deployment URL:** Docker Compose demo, local deployment in video
* **YouTube Video Link:** [video URL] (Duration: MM:SS)
* **MCP Transport Implemented:** stdio
* **Tools Implemented:** Read-only SQLite query tool, Open-Meteo weather tool, Python AST math evaluator
* **Foundation Model Used:** [Enter the model actually shown, or “Offline deterministic replay in the recorded demo. The application also supports OpenAI Chat Completions.”]
```
