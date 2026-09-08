from unittest.mock import Mock

from app.agents.base import AgentContext
from app.agents.iterative_research_agent import IterativeResearchAgent
from app.agents.llm import FakeLLM
from app.models.paper import Paper, PaperSource
from app.services.paper_discovery import PaperDiscoveryService


def _make_paper(title: str, source: PaperSource = PaperSource.ARXIV) -> Paper:
    return Paper(
        source=source,
        external_id="123",
        title=title,
        abstract="Abstract",
        authors=["Author"],
    )


def test_iterative_agent_plans_queries_then_searches():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.side_effect = [
        [_make_paper("Initial Paper A")],
        [_make_paper("Initial Paper B")],
        [_make_paper("Initial Paper C")],
        [_make_paper("Follow-up Paper 1")],
        [_make_paper("Follow-up Paper 2")],
    ]

    agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=FakeLLM(),
        max_rounds=2,
        follow_up_queries=2,
        max_results_per_query=5,
        initial_queries=3,
    )
    context = AgentContext(query="machine learning")
    result = agent.run(context)

    assert result.agent_name == "iterative_research_agent"
    assert result.output["total_papers"] == 5
    assert result.output["planned_queries"] == [
        "machine learning",
        "machine learning survey",
        "machine learning methods",
    ]
    assert len(result.output["search_log"]) == 5  # 3 planned + 2 follow-ups
    assert result.output["follow_up_queries"] == [
        "machine learning applications",
        "machine learning benchmarks",
    ]
    assert mock_discovery.search.call_count == 5


def test_iterative_agent_respects_context_overrides():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.return_value = [_make_paper("Only Paper")]

    agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=FakeLLM(),
        max_rounds=4,
        follow_up_queries=5,
        initial_queries=3,
    )
    context = AgentContext(
        query="transformers",
        data={"max_rounds": 1, "follow_up_queries": 0, "initial_queries": 1},
    )
    result = agent.run(context)

    assert result.output["total_papers"] == 1
    assert len(result.output["search_log"]) == 1
    assert mock_discovery.search.call_count == 1


def test_iterative_agent_deduplicates_papers():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.side_effect = [
        [_make_paper("Same Paper")],
        [_make_paper("Same Paper")],
        [_make_paper("Different Paper")],
        [_make_paper("Same Paper")],
        [_make_paper("Another Paper")],
    ]

    agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=FakeLLM(),
        max_rounds=2,
        follow_up_queries=2,
        max_results_per_query=5,
        initial_queries=3,
    )
    context = AgentContext(query="machine learning")
    result = agent.run(context)

    assert result.output["total_papers"] == 3


def test_iterative_agent_run_stream_emits_events():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.side_effect = [
        [_make_paper("Initial Paper A")],
        [_make_paper("Initial Paper B")],
        [_make_paper("Initial Paper C")],
        [_make_paper("Follow-up Paper 1")],
        [_make_paper("Follow-up Paper 2")],
    ]

    agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=FakeLLM(),
        max_rounds=2,
        follow_up_queries=2,
        max_results_per_query=5,
        initial_queries=3,
    )
    events = list(agent.run_stream(
        AgentContext(query="machine learning", data={"skip_synthesis": False})
    ))

    types = [e["type"] for e in events]
    assert "planned_queries" in types
    assert "search" in types
    assert "paper" in types
    assert "synthesis_chunk" in types
    assert types[-1] == "result"

    result = events[-1]["output"]
    assert result["total_papers"] == 5
    assert result["synthesis"]


def test_parse_query_list_handles_gemma_malformed_output():
    parse = IterativeResearchAgent._parse_query_list

    assert parse(
        '```json\n[\n  "Persian text-to-speech synthesis",\n  "Farsi TTS",\n  "Persian speech synthesis"\n]\n```'
    ) == [
        "Persian text-to-speech synthesis",
        "Farsi TTS",
        "Persian speech synthesis",
    ]

    # Incomplete JSON + SentencePiece underline leak (observed with gemma3n:e4b)
    assert parse('```json\n[\n▁▁"Persian text-to-speech synthesis",') == [
        "Persian text-to-speech synthesis",
    ]

    assert parse('```json\n[\n▁▁"Persian text-to-speech synthesis",\n"Farsi TTS deep learning"\n') == [
        "Persian text-to-speech synthesis",
        "Farsi TTS deep learning",
    ]

    assert parse('<think>planning</think>\n["neural TTS", "Persian speech synthesis"]') == [
        "neural TTS",
        "Persian speech synthesis",
    ]

    # Junk fence / bracket lines must never become search queries
    junk = parse("```json\n[\nnot a real query line without quotes\n")
    assert "```json" not in junk
    assert "[" not in junk

    # Placeholder echoes from weak models (prompt contamination)
    assert parse('["follow-up 1", "follow-up 2", "Persian TTS evaluation"]') == [
        "Persian TTS evaluation",
    ]
    assert parse('["example query 1", "query 2"]') == []


def test_follow_up_falls_back_when_llm_echoes_placeholders():
    class _EchoLLM:
        def bind(self, **kwargs):
            return self

        def invoke(self, prompt):
            class _Response:
                content = '["follow-up 1", "follow-up 2"]'
            return _Response()

    papers = [
        _make_paper("Neural Persian Text-to-Speech with WaveNet"),
        _make_paper("Farsi TTS Evaluation Benchmarks"),
    ]
    agent = IterativeResearchAgent(llm=_EchoLLM())
    queries = agent._generate_follow_up_queries("Persian TTS", papers, 2)
    assert queries
    assert all("follow-up" not in q.lower() for q in queries)
    assert any("Persian" in q or "Farsi" in q or "TTS" in q for q in queries)


def test_message_text_flattens_content_blocks():
    class _Msg:
        content = [{"type": "text", "text": '["alpha", "beta"]'}]

    assert IterativeResearchAgent._message_text(_Msg()) == '["alpha", "beta"]'


def test_plan_search_queries_uses_json_format_for_ollama_only():
    class _Bound:
        def invoke(self, prompt):
            class _Response:
                content = '["bound query one", "bound query two"]'
            return _Response()

    class _OllamaLike:
        __name__ = "ChatOllama"

        def __init__(self):
            self.bound = None

        def bind(self, **kwargs):
            self.bound = kwargs
            return _Bound()

        def invoke(self, prompt):  # pragma: no cover
            raise AssertionError("expected bind(format=json) path")

    # type(llm).__name__ checks the class name
    class ChatOllama(_OllamaLike):
        pass

    llm = ChatOllama()
    agent = IterativeResearchAgent(llm=llm, initial_queries=2)
    queries = agent._plan_search_queries("Persian TTS", 2)
    assert llm.bound == {"format": "json"}
    assert queries == ["bound query one", "bound query two"]


def test_plan_search_queries_skips_json_bind_for_openrouter_style_llm():
    class _CloudLLM:
        def __init__(self):
            self.bound = None

        def bind(self, **kwargs):
            self.bound = kwargs
            return self

        def invoke(self, prompt):
            class _Response:
                content = '["cloud query one", "cloud query two"]'
            return _Response()

    llm = _CloudLLM()
    agent = IterativeResearchAgent(llm=llm, initial_queries=2)
    queries = agent._plan_search_queries("Persian TTS", 2)
    assert llm.bound is None
    assert queries == ["cloud query one", "cloud query two"]


def test_plan_search_queries_falls_back_on_timeout():
    class _TimeoutLLM:
        def invoke(self, prompt):
            raise TimeoutError("Request timed out.")

    question = (
        "What are the latest deep learning methods for Persian text-to-speech "
        "synthesis and how do they compare on naturalness?"
    )
    agent = IterativeResearchAgent(llm=_TimeoutLLM(), initial_queries=3)
    queries = agent._plan_search_queries(question, 3)
    assert len(queries) >= 2
    assert all(q != question for q in queries)
    assert all(len(q) < len(question) for q in queries)
    assert any("Persian" in q or "TTS" in q or "speech" in q.lower() for q in queries)


def test_plan_search_queries_replaces_weak_full_question_echo():
    class _EchoLLM:
        def invoke(self, prompt):
            class _Response:
                content = (
                    '["What are the latest deep learning methods for Persian '
                    'text-to-speech synthesis and how do they compare on naturalness?"]'
                )
            return _Response()

    question = (
        "What are the latest deep learning methods for Persian text-to-speech "
        "synthesis and how do they compare on naturalness?"
    )
    agent = IterativeResearchAgent(llm=_EchoLLM(), initial_queries=3)
    queries = agent._plan_search_queries(question, 3)
    assert len(queries) >= 2
    assert question not in queries


def test_parse_query_list_handles_reasoning_and_object_wrappers():
    parse = IterativeResearchAgent._parse_query_list

    assert parse(
        '<think>I should plan carefully and list topics</think>\n'
        'Here are queries:\n{"queries": ["Persian TTS", "neural speech synthesis"]}'
    ) == ["Persian TTS", "neural speech synthesis"]

    assert parse(
        "<think>unclosed reasoning without end\n"
        '["Farsi text to speech", "Persian TTS evaluation"]'
    ) == ["Farsi text to speech", "Persian TTS evaluation"]


def test_message_text_skips_reasoning_blocks():
    class _Msg:
        content = [
            {"type": "reasoning", "text": "long chain of thought"},
            {"type": "text", "text": '["alpha", "beta"]'},
        ]

    assert IterativeResearchAgent._message_text(_Msg()) == '["alpha", "beta"]'


def test_iterative_agent_deep_search_uses_abstracts_for_follow_ups():
    class _CaptureLLM:
        def __init__(self):
            self.prompts = []

        def invoke(self, prompt):
            self.prompts.append(prompt)
            if "Convert the research question" in prompt:
                class _Response:
                    content = '["machine learning"]'
                return _Response()
            class _Response:
                content = '["refined query"]'
            return _Response()

        def stream(self, prompt):
            self.prompts.append(prompt)
            class _Chunk:
                content = "Synthesis"
            yield _Chunk()

    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.return_value = [
        _make_paper("Paper A"),
    ]

    llm = _CaptureLLM()
    agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=llm,
        max_rounds=2,
        follow_up_queries=1,
        initial_queries=1,
    )

    agent.run(
        AgentContext(
            query="machine learning",
            data={"deep_search": True, "skip_synthesis": False},
        )
    )

    follow_up_prompt = next(
        prompt for prompt in llm.prompts if "Suggest 1 concise follow-up search queries" in prompt
    )
    assert "Abstract:" in follow_up_prompt
    assert "Paper A" in follow_up_prompt
    assert "Abstract" in follow_up_prompt


def test_iterative_agent_handles_no_papers():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.return_value = []

    agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=FakeLLM(),
        max_rounds=2,
        follow_up_queries=2,
    )
    context = AgentContext(query="machine learning", data={"skip_synthesis": False})
    result = agent.run(context)

    assert result.output["total_papers"] == 0
    assert "No papers were found" in result.output["synthesis"]
