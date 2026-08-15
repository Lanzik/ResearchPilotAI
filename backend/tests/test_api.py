from fastapi.testclient import TestClient
from unittest.mock import patch

from app.api.v1.endpoints.agents import get_author_blueprint_agent, get_iterative_research_agent
from app.api.v1.endpoints.discovery import get_discovery_service
from app.main import create_app
from app.models.paper import Paper, PaperSource

app = create_app()
client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_sources():
    response = client.get("/api/v1/discovery/sources")
    assert response.status_code == 200
    data = response.json()
    names = {source["name"] for source in data["sources"]}
    assert names == {"arxiv", "semantic_scholar", "openalex"}


def test_agent_status():
    response = client.get("/api/v1/agents/status")
    assert response.status_code == 200
    data = response.json()
    assert "llm_enabled" in data
    assert "llm_provider" in data
    assert "llm_model" in data
    assert "available_models" in data
    assert isinstance(data["available_models"], list)


def test_set_agent_llm_updates_runtime_selection():
    from app.agents.llm import clear_runtime_llm_selection

    clear_runtime_llm_selection()
    with patch("app.agents.llm.list_ollama_models", return_value=[
        {"provider": "ollama", "model": "llama3.2"},
        {"provider": "ollama", "model": "gemma3n:e4b"},
    ]):
        response = client.put(
            "/api/v1/agents/llm",
            json={"provider": "ollama", "model": "llama3.2"},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["llm_model"] == "llama3.2"
    assert data["selected"] == {"provider": "ollama", "model": "llama3.2"}
    clear_runtime_llm_selection()


def test_get_author_papers():
    class _MockDiscoveryService:
        def search_by_author(self, author_name: str, max_results: int = 50):
            return [
                Paper(
                    source=PaperSource.ARXIV,
                    external_id="1234.5678",
                    title="Example Paper",
                    abstract="An example abstract.",
                    authors=[author_name, "Co Author"],
                    url="https://arxiv.org/abs/1234.5678",
                )
            ]

    app.dependency_overrides[get_discovery_service] = lambda: _MockDiscoveryService()

    response = client.get("/api/v1/discovery/authors/papers", params={"author_name": "Jane Doe"})
    assert response.status_code == 200
    data = response.json()
    assert data["author_name"] == "Jane Doe"
    assert data["total_papers"] == 1
    assert data["papers"][0]["source"] == "arxiv"
    assert data["papers"][0]["authors"][0] == "Jane Doe"

    app.dependency_overrides.pop(get_discovery_service, None)


def test_run_iterative_research_agent():
    class _MockIterativeAgent:
        name = "iterative_research_agent"

        def run(self, context):
            from app.agents.base import AgentResult

            return AgentResult(
                agent_name=self.name,
                output={
                    "query": context.query,
                    "planned_queries": ["ml methods", "ml survey"],
                    "total_papers": 4,
                    "search_log": [
                        {"round": 1, "query": "ml methods", "papers_found": 2, "planned": True}
                    ],
                    "follow_up_queries": ["survey", "applications"],
                    "papers": [],
                    "synthesis": "Iterative synthesis",
                },
            )

    app.dependency_overrides[get_iterative_research_agent] = _MockIterativeAgent

    response = client.post(
        "/api/v1/agents/research/iterative",
        json={"query": "machine learning", "max_rounds": 2, "follow_up_queries": 2},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "machine learning"
    assert data["total_papers"] == 4
    assert data["synthesis"] == "Iterative synthesis"
    assert data["follow_up_queries"] == ["survey", "applications"]
    assert data["planned_queries"] == ["ml methods", "ml survey"]

    app.dependency_overrides.pop(get_iterative_research_agent, None)


def test_run_author_blueprint_agent():
    class _MockBlueprintAgent:
        name = "author_blueprint_agent"

        def run(self, context):
            from app.agents.base import AgentResult

            return AgentResult(
                agent_name=self.name,
                output={
                    "author_name": context.get("author_name"),
                    "total_papers": 3,
                    "top_papers": [{"title": "Paper A"}],
                    "blueprint": {
                        "voice_profile": "Technical and concise.",
                        "section_blueprint": ["Intro", "Method", "Results"],
                        "writing_guidelines": ["Be evidence-driven."],
                        "keywords": ["retrieval", "benchmark"],
                    },
                },
            )

    app.dependency_overrides[get_author_blueprint_agent] = lambda: _MockBlueprintAgent()
    response = client.post(
        "/api/v1/agents/author/blueprint",
        json={"author_name": "Jane Doe", "max_papers": 20, "sources": ["arxiv"]},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["author_name"] == "Jane Doe"
    assert data["total_papers"] == 3
    assert data["blueprint"]["voice_profile"] == "Technical and concise."
    assert data["top_papers"][0]["title"] == "Paper A"

    app.dependency_overrides.pop(get_author_blueprint_agent, None)


def test_run_iterative_research_stream():
    class _MockIterativeAgent:
        name = "iterative_research_agent"

        def run_stream(self, context):
            yield {"type": "status", "message": "Planning…"}
            yield {
                "type": "planned_queries",
                "queries": ["ml methods"],
            }
            yield {
                "type": "search",
                "round": 1,
                "query": "ml methods",
                "papers_found": 2,
                "planned": True,
            }
            yield {
                "type": "synthesis_chunk",
                "chunk": "Partial ",
            }
            yield {
                "type": "synthesis_chunk",
                "chunk": "synthesis",
            }
            yield {
                "type": "result",
                "output": {
                    "query": context.query,
                    "planned_queries": ["ml methods"],
                    "total_papers": 2,
                    "search_log": [],
                    "follow_up_queries": [],
                    "papers": [],
                    "synthesis": "Partial synthesis",
                },
                "metadata": {},
            }

    app.dependency_overrides[get_iterative_research_agent] = _MockIterativeAgent

    with client.stream(
        "POST",
        "/api/v1/agents/research/iterative/stream",
        json={"query": "machine learning"},
    ) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers.get("content-type", "")
        body = response.read().decode()

    assert "data: " in body
    assert '"type": "status"' in body
    assert '"type": "synthesis_chunk"' in body
    assert '"type": "result"' in body
    assert "Partial synthesis" in body

    app.dependency_overrides.pop(get_iterative_research_agent, None)
