from flask import Flask, render_template_string, request
import asyncio
import json
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

app = Flask(__name__)

HTML_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>ResearchPilot AI — Academic Demo</title>
  <style>
    :root {
      --bg: #07111f;
      --panel: #0f1b2e;
      --panel-2: #14253d;
      --text: #f5f7fb;
      --muted: #96a7c1;
      --accent: #54d1ff;
      --accent-2: #8b5cf6;
      --border: rgba(255,255,255,0.08);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, "Segoe UI", Roboto, Arial, sans-serif;
      color: var(--text);
      background: linear-gradient(135deg, var(--bg), #0d2140 60%, #132b4d);
      min-height: 100vh;
      padding: 24px;
    }
    .wrap {
      max-width: 1100px;
      margin: 0 auto;
      background: rgba(15, 27, 46, 0.92);
      border: 1px solid var(--border);
      border-radius: 24px;
      box-shadow: 0 20px 60px rgba(0,0,0,0.35);
      overflow: hidden;
    }
    .hero {
      padding: 36px 36px 24px;
      background: linear-gradient(90deg, rgba(84,209,255,0.16), rgba(139,92,246,0.18));
      border-bottom: 1px solid var(--border);
    }
    .hero h1 { margin: 0 0 8px; font-size: 2rem; }
    .hero p { margin: 0; color: var(--muted); line-height: 1.6; }
    .content { padding: 28px 36px 36px; }
    form {
      display: grid;
      grid-template-columns: 1.6fr 0.5fr auto;
      gap: 12px;
      margin-bottom: 20px;
    }
    input, select, button {
      padding: 12px 14px;
      border-radius: 12px;
      border: 1px solid var(--border);
      font-size: 1rem;
    }
    input, select { background: var(--panel-2); color: var(--text); }
    button {
      background: linear-gradient(90deg, var(--accent), var(--accent-2));
      color: white;
      font-weight: 700;
      border: none;
      cursor: pointer;
    }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 16px 18px;
      margin-bottom: 14px;
    }
    .title { font-size: 1.05rem; font-weight: 700; margin-bottom: 6px; }
    .meta { color: var(--muted); font-size: 0.95rem; margin-bottom: 6px; }
    .pill { display: inline-block; padding: 4px 10px; border-radius: 999px; background: rgba(84,209,255,0.15); color: var(--accent); font-size: 0.82rem; margin-right: 6px; }
    .link { color: var(--accent); text-decoration: none; font-weight: 600; }
    .empty { color: var(--muted); padding: 24px; text-align: center; border: 1px dashed var(--border); border-radius: 16px; }
    @media (max-width: 800px) {
      form { grid-template-columns: 1fr; }
      .hero { padding: 28px 20px 20px; }
      .content { padding: 20px; }
    }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <h1>ResearchPilot AI</h1>
      <p>Live academic search demo for professors and students. Ask for a topic and discover recent papers from ArXiv in seconds.</p>
    </div>
    <div class="content">
      <form method="get">
        <input name="q" value="{{ query }}" placeholder="Try: large language models, robotics, diffusion models" />
        <select name="max_results">
          <option value="3" {% if max_results == '3' %}selected{% endif %}>3 papers</option>
          <option value="5" {% if max_results == '5' %}selected{% endif %}>5 papers</option>
          <option value="8" {% if max_results == '8' %}selected{% endif %}>8 papers</option>
        </select>
        <button type="submit">Search</button>
      </form>

      {% if results is defined %}
        {% if results %}
          {% for paper in results %}
          <div class="card">
            <div class="title">{{ paper.title }}</div>
            <div class="meta">{{ paper.authors }} • {{ paper.published }}</div>
            <div style="margin-bottom: 8px;">
              {% for category in paper.categories %}
              <span class="pill">{{ category }}</span>
              {% endfor %}
            </div>
            <a class="link" href="{{ paper.url }}" target="_blank" rel="noreferrer">Open paper</a>
          </div>
          {% endfor %}
        {% else %}
          <div class="empty">No papers found. Try a broader research topic.</div>
        {% endif %}
      {% else %}
        <div class="empty">Enter a research topic to see a live demo of ArXiv paper discovery.</div>
      {% endif %}
    </div>
  </div>
</body>
</html>
"""


async def search_arxiv(query: str, max_results: int = 5) -> list[dict]:
    server_params = StdioServerParameters(
        command="python",
        args=["-m", "arxiv_mcp_server"],
        env=None,
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool_names = [tool.name for tool in tools.tools]
            search_tool_name = "search_papers" if "search_papers" in tool_names else "search"
            if search_tool_name not in tool_names:
                return []

            result = await session.call_tool(search_tool_name, {"query": query, "max_results": max_results})
            content = result.content or []
            for item in content:
                payload = getattr(item, "text", None) or str(item)
                try:
                    parsed = json.loads(payload)
                    papers = parsed.get("papers", [])
                    normalized = []
                    for paper in papers:
                        normalized.append({
                            "title": paper.get("title", "Untitled"),
                            "authors": ", ".join(paper.get("authors", [])) or "Unknown authors",
                            "published": paper.get("published", "Unknown date"),
                            "url": paper.get("url", ""),
                            "categories": paper.get("categories", [])[:3],
                        })
                    return normalized
                except json.JSONDecodeError:
                    return []
    return []


@app.route("/", methods=["GET"])
def index():
    query = request.args.get("q", "").strip()
    max_results = request.args.get("max_results", "5")

    if query:
        results = asyncio.run(search_arxiv(query, max_results=int(max_results)))
    else:
        results = []

    return render_template_string(
        HTML_TEMPLATE,
        query=query,
        max_results=max_results,
        results=results,
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
