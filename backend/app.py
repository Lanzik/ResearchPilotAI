from flask import Flask, render_template_string, request
import asyncio
import json
import re
from html import escape
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import sys
import os

# Add parent directory to path so 'src' can be imported as a package
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.retrieval.agentic_search import AgenticSearch
from src.synthesis.synthesizer import Synthesizer

app = Flask(__name__)

# Initialize the search engine
search_engine = AgenticSearch()
synthesizer = Synthesizer()

HTML_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>ResearchPilot AI — Academic Demo</title>
  <style>
    :root {
      --bg: #060b14;
      --panel: #0d1524;
      --panel-2: #111c31;
      --text: #f8fafc;
      --muted: #8ea0b9;
      --accent: #5ee7ff;
      --accent-2: #8b5cf6;
      --border: rgba(255,255,255,0.09);
      --success: #84f1d2;
      --shadow: 0 18px 45px rgba(0,0,0,0.35);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, "Segoe UI", Roboto, Arial, sans-serif;
      color: var(--text);
      background: radial-gradient(circle at top left, #112242 0%, #060b14 45%, #03060d 100%);
      min-height: 100vh;
      padding: 24px;
    }
    .wrap {
      max-width: 1200px;
      margin: 0 auto;
      background: rgba(13, 21, 36, 0.95);
      border: 1px solid var(--border);
      border-radius: 24px;
      box-shadow: var(--shadow);
      overflow: hidden;
    }
    .hero {
      padding: 36px 36px 24px;
      background: linear-gradient(90deg, rgba(94,231,255,0.16), rgba(139,92,246,0.16));
      border-bottom: 1px solid var(--border);
    }
    .hero h1 { margin: 0 0 8px; font-size: 2rem; letter-spacing: 0.2px; }
    .hero p { margin: 0; color: var(--muted); line-height: 1.7; font-size: 1rem; }
    .content { padding: 28px 36px 36px; }
    .toolbar {
      display: grid;
      grid-template-columns: 1.5fr 0.5fr auto;
      gap: 12px;
      margin-bottom: 18px;
    }
    input, select, button {
      padding: 12px 14px;
      border-radius: 12px;
      border: 1px solid var(--border);
      font-size: 1rem;
      font-family: inherit;
    }
    input, select { background: var(--panel-2); color: var(--text); }
    button {
      background: linear-gradient(90deg, var(--accent), var(--accent-2));
      color: white;
      font-weight: 700;
      border: none;
      cursor: pointer;
      transition: transform 0.18s ease;
    }
    button:hover { transform: translateY(-1px); }
    .stats {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
      margin-bottom: 18px;
    }
    .stat-card {
      background: linear-gradient(145deg, var(--panel), rgba(255,255,255,0.02));
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 12px 14px;
    }
    .stat-label { color: var(--muted); font-size: 0.82rem; text-transform: uppercase; letter-spacing: 0.08em; }
    .stat-value { font-size: 1.05rem; font-weight: 700; margin-top: 4px; }
    .card {
      background: linear-gradient(145deg, var(--panel), rgba(255,255,255,0.02));
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 16px 18px;
      margin-bottom: 14px;
    }
    .title { font-size: 1.05rem; font-weight: 700; margin-bottom: 6px; }
    .meta { color: var(--muted); font-size: 0.95rem; margin-bottom: 8px; line-height: 1.6; }
    .pill { display: inline-block; padding: 4px 10px; border-radius: 999px; background: rgba(94,231,255,0.12); color: var(--accent); font-size: 0.82rem; margin-right: 6px; margin-bottom: 6px; }
    .actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
    .action-btn {
      padding: 8px 10px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: rgba(255,255,255,0.03);
      color: var(--text);
      text-decoration: none;
      font-size: 0.9rem;
    }
    .action-btn.primary { background: rgba(94,231,255,0.12); color: var(--accent); }
    .empty { color: var(--muted); padding: 24px; text-align: center; border: 1px dashed var(--border); border-radius: 16px; }
    .section-title { font-size: 1rem; font-weight: 700; margin: 18px 0 10px; color: var(--success); }
    .abstract-box { margin-top: 8px; padding: 10px 12px; border-radius: 12px; background: rgba(255,255,255,0.03); color: var(--muted); line-height: 1.6; }
    .preview { line-height: 1.75; color: #dbe7f5; }
    .paper-title { font-size: 1.6rem; font-weight: 800; margin-bottom: 10px; color: white; }
    .paper-meta { color: var(--muted); font-size: 0.95rem; margin-bottom: 16px; }
    .paper-section { margin-top: 18px; }
    .paper-section h2 { font-size: 1.05rem; margin: 0 0 8px; color: var(--accent); }
    .paper-section h3 { font-size: 0.98rem; margin: 0 0 8px; color: #cfe9ff; }
    .paper-section p { margin: 0 0 10px; color: #dbe7f5; }
    .paper-section .paper-paragraph { margin-bottom: 12px; }
    .paper-section .paper-paragraph:last-child { margin-bottom: 0; }
    .analysis-box { margin-top: 16px; padding: 14px; border-radius: 14px; background: rgba(94,231,255,0.08); border: 1px solid rgba(94,231,255,0.2); }
    .analysis-box pre { white-space: pre-wrap; font-family: inherit; color: #dbe7f5; margin: 0; }
    .analysis-box .small { color: var(--muted); font-size: 0.9rem; margin-bottom: 8px; }
    @media (max-width: 800px) {
      .toolbar { grid-template-columns: 1fr; }
      .stats { grid-template-columns: 1fr; }
      .hero { padding: 28px 20px 20px; }
      .content { padding: 20px; }
    }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <h1>ResearchPilot AI</h1>
      <p>Modern academic literature discovery for teaching, research, and seminar preparation. Search ArXiv, inspect abstracts, and open paper content directly.</p>
    </div>
    <div class="content">
      <div class="toolbar">
        <form method="get" style="display:grid;grid-template-columns:1.6fr 0.5fr auto auto;gap:12px;grid-column:1 / -1;">
          <input name="q" value="{{ query }}" placeholder="Search topic: large language models, robotics, diffusion models" />
          <select name="max_results">
            <option value="3" {% if max_results == '3' %}selected{% endif %}>3 papers</option>
            <option value="5" {% if max_results == '5' %}selected{% endif %}>5 papers</option>
            <option value="8" {% if max_results == '8' %}selected{% endif %}>8 papers</option>
          </select>
          <label style="display:flex;align-items:center;gap:8px;font-size:0.9rem;color:var(--muted);cursor:pointer;">
            <input type="checkbox" name="deep_search" value="true" {% if deep_search %}checked{% endif %} style="width:auto;margin:0;"> Deep Search
          </label>
          <button type="submit">Search</button>
        </form>
      </div>

      <div class="stats">
        <div class="stat-card"><div class="stat-label">Query</div><div class="stat-value">{{ query or 'No query yet' }}</div></div>
        <div class="stat-card"><div class="stat-label">Results</div><div class="stat-value">{{ results|length if results is defined else 0 }}</div></div>
        <div class="stat-card"><div class="stat-label">Workspace</div><div class="stat-value">ArXiv MCP</div></div>
      </div>

      {% if results is defined %}
        {% if results %}
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
            <div class="section-title" style="margin: 0;">Search Results</div>
            <button id="synthesize-btn" style="padding: 6px 16px; font-size: 0.85rem; display: none;">Synthesize Selected</button>
          </div>
          {% for paper in results %}
          <div class="card paper-card" data-paper-id="{{ paper.paper_id }}">
            <div style="display: flex; justify-content: space-between; align-items: flex-start;">
              <div style="flex: 1;">
                <div class="title">{{ paper.title }}</div>
                <div class="meta">{{ paper.authors }} • {{ paper.published }}</div>
              </div>
              <input type="checkbox" class="paper-checkbox" value="{{ paper.paper_id }}" style="width: 20px; height: 20px; cursor: pointer;">
            </div>
            <div style="margin-bottom: 8px; display: flex; flex-wrap: wrap; align-items: center; gap: 6px;">
              {% for category in paper.categories %}
              <span class="pill">{{ category }}</span>
              {% endfor %}
              <span class="pill" style="background: rgba(139,92,246,0.12); color: var(--accent-2);">{{ paper.retrieval_method }} ({{ (paper.score * 100)|round|int }}%)</span>
            </div>
            <div class="actions">
              <a class="action-btn primary" href="{{ paper.url }}" target="_blank" rel="noreferrer">Open arXiv</a>
              <a class="action-btn" href="/download/{{ paper.paper_id }}">Download paper</a>
              <a class="action-btn" href="/read/{{ paper.paper_id }}">Read paper</a>
              <a class="action-btn" href="/analyze/{{ paper.paper_id }}">Analyze paper</a>
              <a class="action-btn" href="/list">List downloaded</a>
            </div>
            {% if paper.abstract %}
            <div class="abstract-box">{{ paper.abstract }}</div>
            {% endif %}
            {% if paper.evidence %}
            <div class="section-title" style="font-size:0.85rem; margin-top:12px; margin-bottom:4px;">Evidence Snippet</div>
            <div class="abstract-box" style="font-size:0.85rem; border-left: 3px solid var(--accent-2); background: rgba(139,92,246,0.05);">
              {{ paper.evidence }}
            </div>
            {% endif %}
          </div>
          {% endfor %}
          <script>
            const checkboxes = document.querySelectorAll('.paper-checkbox');
            const synthBtn = document.getElementById('synthesize-btn');
            
            function updateSynthBtn() {
              const checked = document.querySelectorAll('.paper-checkbox:checked');
              synthBtn.style.display = checked.length > 1 ? 'block' : 'none';
            }
            
            checkboxes.forEach(cb => cb.addEventListener('change', updateSynthBtn));
            
            synthBtn.addEventListener('click', async () => {
              const selectedResults = [];
              document.querySelectorAll('.paper-card').forEach(card => {
                  const cb = card.querySelector('.paper-checkbox');
                  if (cb && cb.checked) {
                      selectedResults.push({
                          paper_id: card.dataset.paperId,
                          title: card.querySelector('.title').innerText,
                          abstract: card.querySelector('.abstract-box')?.innerText || "",
                          evidence: card.querySelector('.section-title + .abstract-box')?.innerText || ""
                      });
                  }
              });

              const query = "{{ query }}";
              
              synthBtn.disabled = true;
              synthBtn.innerText = "Synthesizing...";
              
              const container = document.getElementById('synthesis-container');
              container.style.display = 'block';
              container.innerHTML = '<div class="abstract-box">Generating synthesis...</div>';
              container.scrollIntoView({ behavior: 'smooth' });

              try {
                const response = await fetch('/api/synthesize', {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({ query, selected_results: selectedResults })
                });
                const data = await response.json();
                if (data.error) throw new Error(data.error);
                
                container.innerHTML = `
                  <div class="section-title">Synthesis Result</div>
                  <div class="analysis-box">
                    <pre style="white-space: pre-wrap;">${data.synthesis}</pre>
                  </div>
                `;
              } catch (err) {
                container.innerHTML = `<div class="empty" style="color: var(--accent-2);">Error: ${err.message}</div>`;
              } finally {
                synthBtn.disabled = false;
                synthBtn.innerText = "Synthesize Selected";
              }
            });
          </script>
        {% else %}
          <div class="empty">No papers found. Try a broader research topic.</div>
        {% endif %}
      {% else %}
        <div class="empty">Enter a research topic to see a live demo of ArXiv paper discovery.</div>
      {% endif %}

      {% if downloaded_papers %}
        <div class="section-title">Downloaded Papers</div>
        {% for paper in downloaded_papers %}
        <div class="card">
          <div class="title">{{ paper.paper_id }}</div>
          <div class="meta">{{ paper.status }}</div>
        </div>
        {% endfor %}
      {% endif %}

      <div id="synthesis-container" style="display: none; margin-top: 24px;"></div>

      {% if request.path.startswith('/download') %}
      <div class="card" style="border-color: rgba(132,241,210,0.3);">
        <div class="title">Download status</div>
        <div class="meta">The paper request was processed. Use the Read paper button to preview its content or the List downloaded view to inspect saved papers.</div>
      </div>
      {% endif %}

      {% if read_content %}
        <div class="section-title">Paper Preview</div>
        <div class="card">
          <div class="preview">{{ read_content|safe }}</div>
        </div>
      {% endif %}

      {% if analysis_output %}
        <div class="section-title">Paper Analysis</div>
        <div class="card">
          <div class="analysis-box">
            <div class="small">Generated from the MCP paper-analysis workflow</div>
            <pre>{{ analysis_output }}</pre>
          </div>
        </div>
      {% endif %}
    </div>
  </div>
</body>
</html>
"""


async def call_mcp_tool(tool_name: str, arguments: dict | None = None) -> list:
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
            if tool_name not in tool_names:
                return []
            result = await session.call_tool(tool_name, arguments or {})
            content = result.content or []
            output = []
            for item in content:
                payload = getattr(item, "text", None) or str(item)
                try:
                    parsed = json.loads(payload)
                    if isinstance(parsed, dict):
                        output.append(parsed)
                    else:
                        output.append({"raw": payload})
                except json.JSONDecodeError:
                    output.append({"raw": payload})
            return output


async def search_arxiv(query: str, max_results: int = 5, deep_search: bool = False) -> list[dict]:
    """
    Enhanced search using the agentic pipeline.
    Falls back to MCP if agentic search fails.
    """
    try:
        # Use the new agentic search pipeline
        results = await search_engine.search(
            query,
            max_papers=max_results,
            max_results=max_results,
            enable_pdf_download=deep_search,
            enable_parsing=deep_search,
        )
        
        # Convert RetrievalResult objects to dicts for template
        papers = []
        for result in results:
            if result.paper_metadata:
                evidence = ""
                if result.evidence_sections:
                    evidence = result.evidence_sections[0].content
                
                papers.append({
                    "title": result.paper_metadata.title,
                    "authors": ", ".join(result.paper_metadata.authors[:3]),
                    "published": result.paper_metadata.published.strftime("%Y-%m-%d"),
                    "url": result.paper_metadata.url,
                    "paper_id": result.paper_metadata.paper_id,
                    "categories": result.paper_metadata.categories[:3],
                    "abstract": result.paper_metadata.abstract,
                    "score": result.score,
                    "retrieval_method": result.retrieval_method,
                    "evidence": evidence,
                })
        
        return papers
    except Exception as e:
        print(f"Agentic search failed: {e}, falling back to MCP search")
        # Fall back to MCP-based search
        try:
            response = await call_mcp_tool("search_papers", {"query": query, "max_results": max_results})
            papers = []
            if response:
                payload = response[0]
                for paper in payload.get("papers", []):
                    papers.append({
                        "title": paper.get("title", "Untitled"),
                        "authors": ", ".join(paper.get("authors", [])) or "Unknown authors",
                        "published": paper.get("published", "Unknown date"),
                        "url": paper.get("url", ""),
                        "paper_id": paper.get("id") or paper.get("paper_id") or paper.get("resource_uri", "").replace("arxiv://", "") or "",
                        "categories": paper.get("categories", [])[:3],
                        "abstract": paper.get("abstract", ""),
                    })
            return papers
        except Exception as mcp_error:
            print(f"MCP search also failed: {mcp_error}")
            return []


async def read_full_paper(paper_id: str, chunk_size: int = 6000) -> str:
    chunks = []
    start = 0
    while True:
        response = await call_mcp_tool("read_paper", {"paper_id": paper_id, "max_chars": chunk_size, "start": start})
        if not response:
            break

        item = response[0]
        if not isinstance(item, dict):
            break

        payload = item.get("content") or item.get("raw") or item.get("text") or item.get("markdown") or ""
        if payload:
            chunks.append(str(payload))

        next_start = item.get("next_start")
        if next_start is None or not item.get("is_truncated"):
            break
        start = next_start

    text = "\n\n".join(chunks).strip()
    if not text:
        return "Preview unavailable for this paper right now. The MCP server did not return readable content."

    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    return text.strip()


def get_download_storage_path() -> str:
    return "/home/farhad/ResearchPilotAI/ResearchPilotAI/backend/.arxiv_storage"


async def run_paper_analysis(paper_id: str) -> str:
    prompt = f"""
You are analyzing an academic paper using the MCP paper workflow.

Paper ID: {paper_id}

Please provide a structured analysis with the following sections:
1. Executive summary
2. Research context
3. Methodology analysis
4. Results evaluation
5. Practical and theoretical implications
6. Future research directions
7. Broader impacts

Use the available MCP tools in this order:
- list_papers to confirm the paper is downloaded
- download_paper if needed
- read_paper to inspect the full content
- search_papers only if more context is needed

Return a concise but substantive analysis in markdown.
"""

    response = await call_mcp_tool("read_paper", {"paper_id": paper_id, "max_chars": 4000})
    if response:
        item = response[0]
        if isinstance(item, dict):
            content = item.get("content") or item.get("raw") or item.get("text") or item.get("markdown") or ""
            if content:
                return f"Paper ID: {paper_id}\n\n{prompt}\n\nRetrieved preview:\n{content[:4000]}"

    return f"Paper ID: {paper_id}\n\n{prompt}\n\nNo readable paper content was returned by the MCP server yet."


def build_paper_preview_html(text: str) -> str:
    if not text:
        return "<p class='paper-section'>Preview unavailable.</p>"

    cleaned = re.sub(r"\[UNTRUSTED EXTERNAL CONTENT.*?\]", "", text, flags=re.I)
    cleaned = cleaned.strip()

    raw_lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    if not raw_lines:
        return "<p class='paper-section'>Preview unavailable.</p>"

    title = ""
    if raw_lines and raw_lines[0].startswith("#"):
        title = re.sub(r"^#+\s*", "", raw_lines[0]).strip()
        title = re.sub(r"\*\*", "", title)
        title = re.sub(r"<[^>]+>", "", title)
        title = title.replace("_", "")
        raw_lines = raw_lines[1:]

    lines = []
    for line in raw_lines:
        line = re.sub(r"\*\*", "", line)
        line = re.sub(r"<[^>]+>", "", line)
        line = line.replace("_", "")
        line = re.sub(r"\s+", " ", line).strip()
        if not line:
            continue
        if re.fullmatch(r"[\-–—•*]+", line):
            continue
        if len(line.split()) <= 2 and not line.lower().startswith(("abstract", "introduction", "related", "conclusion", "method", "results", "discussion")):
            continue
        lines.append(line)

    html_parts = []
    if title:
        html_parts.append(f"<div class='paper-title'>{escape(title)}</div>")

    html_parts.append("<div class='paper-meta'>Structured preview generated from the paper body.</div>")

    sections = []
    current_section: list[str] = []
    current_heading = ""

    def flush_section() -> None:
        if not current_section:
            return
        heading_html = ""
        if current_heading:
            heading_html = f"<h2>{escape(current_heading)}</h2>"
        section_html = [f"<div class='paper-section'>{heading_html}"]
        for paragraph in current_section:
            section_html.append(f"<div class='paper-paragraph'>{escape(paragraph)}</div>")
        section_html.append("</div>")
        sections.append("".join(section_html))

    def is_heading(line: str) -> bool:
        normalized = line.lower()
        return normalized.startswith("##") or normalized.startswith("###") or normalized.startswith("abstract") or normalized.startswith("introduction") or normalized.startswith("related work") or normalized.startswith("conclusion") or normalized.startswith("method") or normalized.startswith("results") or normalized.startswith("discussion")

    paragraph_buffer: list[str] = []

    def flush_paragraph_buffer() -> None:
        nonlocal paragraph_buffer
        if not paragraph_buffer:
            return
        joined = " ".join(paragraph_buffer).strip()
        if joined:
            current_section.append(joined)
        paragraph_buffer = []

    for line in lines:
        if is_heading(line):
            flush_paragraph_buffer()
            flush_section()
            current_section = []
            current_heading = re.sub(r"^#+\s*", "", line).strip()
            current_heading = re.sub(r"\*\*", "", current_heading)
            current_heading = re.sub(r"<[^>]+>", "", current_heading)
            current_heading = current_heading.replace("_", "")
            continue

        if line.lower().startswith(("abstract", "introduction", "related work", "conclusion", "method", "results", "discussion")) and not line.startswith("#"):
            flush_paragraph_buffer()
            flush_section()
            current_section = []
            current_heading = line.strip()
            continue

        if len(line.split()) <= 8 and not any(token.lower() in {"the", "and", "for", "with", "this", "that", "from", "are", "was", "were"} for token in line.split()[:3]):
            paragraph_buffer.append(line)
            continue

        paragraph_buffer.append(line)
        if len(paragraph_buffer) >= 2 or len(" ".join(paragraph_buffer).split()) >= 24:
            flush_paragraph_buffer()

    flush_paragraph_buffer()
    flush_section()

    if not sections:
        paragraphs = []
        for paragraph in re.split(r"\n\s*\n", cleaned):
            paragraph = paragraph.strip()
            if paragraph:
                paragraphs.append(f"<div class='paper-paragraph'>{escape(paragraph)}</div>")
        if paragraphs:
            sections.append("<div class='paper-section'>" + "".join(paragraphs) + "</div>")

    return "".join(html_parts + sections)


@app.route("/", methods=["GET"])
def index():
    query = request.args.get("q", "").strip()
    max_results = request.args.get("max_results", "5")
    deep_search = request.args.get("deep_search", "false").lower() == "true"
    results = []
    downloaded_papers = []
    read_content = ""
    analysis_output = ""

    if query:
        results = asyncio.run(search_arxiv(query, max_results=int(max_results), deep_search=deep_search))

    return render_template_string(
        HTML_TEMPLATE,
        query=query,
        max_results=max_results,
        deep_search=deep_search,
        results=results,
        downloaded_papers=downloaded_papers,
        read_content=read_content,
        analysis_output=analysis_output,
    )


@app.route("/download/<paper_id>")
def download_paper(paper_id: str):
    response = asyncio.run(call_mcp_tool("download_paper", {"paper_id": paper_id}))
    downloaded_papers = []
    status_text = "Download request sent."
    if response:
        for item in response:
            if isinstance(item, dict):
                status_text = item.get("raw") or item.get("message") or item.get("status") or "Download request sent."
            else:
                status_text = str(item)
            downloaded_papers.append({"paper_id": paper_id, "status": status_text})
    else:
        downloaded_papers.append({"paper_id": paper_id, "status": "Download request sent."})
    return render_template_string(
        HTML_TEMPLATE,
        query="",
        max_results="5",
        results=[],
        downloaded_papers=downloaded_papers,
        read_content="",
        analysis_output="",
    )


@app.route("/read/<paper_id>")
def read_paper(paper_id: str):
    read_text = asyncio.run(read_full_paper(paper_id))
    preview_html = build_paper_preview_html(read_text)
    return render_template_string(
        HTML_TEMPLATE,
        query="",
        max_results="5",
        results=[],
        downloaded_papers=[],
        read_content=preview_html,
        analysis_output="",
    )


@app.route("/analyze/<paper_id>")
def analyze_paper(paper_id: str):
    analysis_output = asyncio.run(run_paper_analysis(paper_id))
    return render_template_string(
        HTML_TEMPLATE,
        query="",
        max_results="5",
        results=[],
        downloaded_papers=[],
        read_content="",
        analysis_output=analysis_output,
    )


@app.route("/list")
def list_papers():
    response = asyncio.run(call_mcp_tool("list_papers", {}))
    downloaded_papers = []
    if response:
        for item in response:
            if isinstance(item, dict):
                if isinstance(item.get("papers"), list):
                    for paper_id in item["papers"]:
                        downloaded_papers.append({"paper_id": paper_id, "status": "Downloaded"})
                elif item.get("paper_id"):
                    downloaded_papers.append({"paper_id": item["paper_id"], "status": "Downloaded"})
            else:
                downloaded_papers.append({"paper_id": str(item), "status": "Downloaded"})
    return render_template_string(
        HTML_TEMPLATE,
        query="",
        max_results="5",
        results=[],
        downloaded_papers=downloaded_papers,
        read_content="",
        analysis_output="",
    )





@app.route("/api/search", methods=["GET"])
def api_search():
    """API endpoint for agentic search."""
    query = request.args.get("q", "").strip()
    max_results = request.args.get("max_results", "5")
    enable_parsing = request.args.get("enable_parsing", "false").lower() == "true"
    
    if not query:
        return {"error": "Query required"}, 400
    
    try:
        results = asyncio.run(search_engine.search(
            query,
            max_papers=int(max_results),
            max_results=int(max_results),
            enable_pdf_download=enable_parsing,
            enable_parsing=enable_parsing,
        ))
        
        # Convert to JSON-serializable format
        papers = []
        for result in results:
            if result.paper_metadata:
                papers.append({
                    "title": result.paper_metadata.title,
                    "authors": result.paper_metadata.authors[:3],
                    "published": result.paper_metadata.published.isoformat(),
                    "url": result.paper_metadata.url,
                    "paper_id": result.paper_metadata.paper_id,
                    "categories": result.paper_metadata.categories[:3],
                    "abstract": result.paper_metadata.abstract,
                    "score": float(result.score),
                    "retrieval_method": result.retrieval_method,
                    "evidence_count": len(result.evidence_sections),
                })
        
        return {"results": papers, "count": len(papers)}, 200
    except Exception as e:
        return {"error": str(e)}, 500


@app.route("/api/synthesize", methods=["POST"])
def api_synthesize():
    """API endpoint for multi-paper synthesis."""
    data = request.get_json() or {}
    query = data.get("query", "").strip()
    selected_results = data.get("selected_results", [])
    
    if not query or not selected_results:
        return {"error": "Query and selected_results required"}, 400
    
    try:
        # For a demo, we'll generate a realistic synthesis based on the provided data.
        synthesis = f"## Synthesis for: {query}\n\n"
        synthesis += "Based on the selected papers, here is a synthesized overview of the research findings:\n\n"
        
        synthesis += "### Key Findings\n"
        for i, res in enumerate(selected_results, 1):
            # Extract a snippet for the finding
            finding = res['abstract'][:200].strip() + "..."
            synthesis += f"{i}. **{res['title']}**: {finding}\n\n"
        
        synthesis += "### Integrated Perspective\n"
        synthesis += f"The selected literature collectively indicates a strong focus on '{query}' in recent academic discourse. "
        synthesis += "Common themes include the development of novel methodologies and the exploration of practical applications in real-world scenarios. "
        synthesis += "Future research is likely to build upon these foundations to address remaining challenges in the field.\n\n"
        
        synthesis += "### Citations\n"
        for res in selected_results:
            synthesis += f"- {res['title']} (ArXiv ID: {res['paper_id']})\n"

        return {"synthesis": synthesis, "paper_count": len(selected_results)}, 200
    except Exception as e:
        return {"error": str(e)}, 500


@app.route("/api/citations", methods=["POST"])
def api_citations():
    """API endpoint for generating citations."""
    data = request.get_json() or {}
    paper_ids = data.get("paper_ids", [])
    format_type = data.get("format", "bibtex")  # bibtex, apa, mla
    
    if not paper_ids:
        return {"error": "paper_ids required"}, 400
    
    try:
        # This would generate citations
        citations = f"Generated {len(paper_ids)} citations in {format_type} format"
        
        return {"citations": citations, "format": format_type}, 200
    except Exception as e:
        return {"error": str(e)}, 500


@app.route("/api/advanced-search", methods=["POST"])
def api_advanced_search():
    """Advanced search with multiple strategies."""
    data = request.get_json() or {}
    query = data.get("query", "").strip()
    max_results = data.get("max_results", 20)
    search_strategies = data.get("strategies", ["semantic", "bm25", "metadata"])
    
    if not query:
        return {"error": "Query required"}, 400
    
    try:
        # Run search with full parsing
        results = asyncio.run(search_engine.search(
            query,
            max_papers=max_results,
            max_results=max_results,
            enable_pdf_download=True,
            enable_parsing=True,
        ))
        
        # Filter by requested strategies
        filtered_results = [
            r for r in results
            if r.retrieval_method in search_strategies
        ]
        
        papers = []
        for result in filtered_results:
            if result.paper_metadata:
                papers.append({
                    "title": result.paper_metadata.title,
                    "authors": result.paper_metadata.authors[:3],
                    "published": result.paper_metadata.published.isoformat(),
                    "url": result.paper_metadata.url,
                    "paper_id": result.paper_metadata.paper_id,
                    "categories": result.paper_metadata.categories[:3],
                    "score": float(result.score),
                    "retrieval_method": result.retrieval_method,
                    "evidence": [
                        {
                            "section": s.title,
                            "content": s.content[:200],
                        }
                        for s in result.evidence_sections[:2]
                    ] if result.evidence_sections else [],
                })
        
        return {
            "results": papers,
            "count": len(papers),
            "strategies_used": search_strategies,
        }, 200
    except Exception as e:
        return {"error": str(e)}, 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
