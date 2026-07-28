from app.agents.paper_chat_agent import PaperChatAgent
from app.agents.llm import FakeLLM
from app.services.metadata_extractor import extract_paper_metadata
from app.services.paper_rag import build_paper_context


def test_extract_paper_metadata():
    paper = {
        "id": "arxiv:1",
        "source": "arxiv",
        "external_id": "1",
        "title": "Test",
        "authors": ["A"],
        "abstract": "Abs",
        "published": "2024-06-01T00:00:00",
        "metadata": {"citation_count": 3},
    }
    record = extract_paper_metadata(paper)
    assert record["year"] == "2024"
    assert record["citation_count"] == 3


def test_build_paper_context_includes_abstract():
    papers = [{"id": "arxiv:1", "title": "T", "authors": ["A"], "abstract": "Important finding"}]
    context = build_paper_context(papers)
    assert "Important finding" in context
    assert "arxiv:1" in context


def test_paper_chat_agent_fake_llm():
    agent = PaperChatAgent(llm=FakeLLM())
    papers = [{"id": "arxiv:1", "title": "Paper One", "authors": [], "abstract": "Content"}]
    reply = "".join(agent.chat_stream("What methods are used?", papers))
    assert "Paper One" in reply or "1 selected" in reply or "placeholder" in reply.lower()
