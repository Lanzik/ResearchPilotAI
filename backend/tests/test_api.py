from fastapi.testclient import TestClient

from app.api.v1.endpoints.agents import get_iterative_research_agent
from app.main import create_app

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
