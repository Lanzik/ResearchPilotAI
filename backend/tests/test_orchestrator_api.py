from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import create_app

app = create_app()
client = TestClient(app)

SAMPLE_PAPER = {
    "id": "arxiv:2301.12345",
    "source": "arxiv",
    "external_id": "2301.12345",
    "title": "Sample Paper",
    "authors": ["Alice Author"],
    "abstract": "An abstract about machine learning.",
    "categories": ["cs.LG"],
    "published": "2023-01-15T00:00:00",
    "url": "https://example.com/paper",
    "pdf_url": "https://example.com/paper.pdf",
    "metadata": {"citation_count": 10},
}


def test_orchestrator_run_analyze_endpoint():
    mock_result = {
        "workflow": "analyze",
        "crew_output": "Analysis complete.",
        "query": "methods",
        "total_papers": 1,
        "papers": [SAMPLE_PAPER],
        "metadata": [{"title": "Sample Paper", "year": "2023"}],
        "synthesis": "Synthesis of Sample Paper.",
        "search_log": [],
        "planned_queries": [],
        "follow_up_queries": [],
        "focus": "methods",
    }

    with patch(
        "app.api.v1.endpoints.orchestrator.ResearchCrewOrchestrator.run",
        return_value=mock_result,
    ):
        response = client.post(
            "/api/v1/orchestrator/run",
            json={
                "workflow": "analyze",
                "query": "methods",
                "papers": [SAMPLE_PAPER],
                "focus": "methods",
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["workflow"] == "analyze"
    assert data["synthesis"] == "Synthesis of Sample Paper."
    assert data["metadata"][0]["title"] == "Sample Paper"
