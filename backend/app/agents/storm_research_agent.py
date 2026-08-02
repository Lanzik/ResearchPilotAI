from __future__ import annotations

"""StormResearchAgent — full Stanford STORM-style research planning pipeline.

Phases
------
1. Understand research goal
2. Generate perspectives
3. Simulated expert interviews (grounded)
4. Knowledge gap analysis
5. Research planning / roadmap
6. Mind map + suggested next papers + report

The agent plans research; it does not answer the user's question as a final claim.
"""

import json
import logging
import re
from collections.abc import Iterator
from typing import Any

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.conversation_simulator import ConversationSimulator
from app.agents.llm import FakeLLM
from app.agents.outline_synthesizer import OutlineSynthesizer
from app.agents.perspective_agent import PerspectiveAgent
from app.services.paper_discovery import PaperDiscoveryService
from app.services.storm_store import StormStore, storm_store

logger = logging.getLogger(__name__)


class StormResearchAgent(BaseAgent):
    """End-to-end STORM research planner.

    Context keys
    ------------
    topic                        : str
    max_perspectives             : int
    max_turns                    : int
    max_papers_per_perspective   : int
    retrieve_papers              : bool
    build_outline                : bool
    session_id                   : str | None
    """

    name = "storm_research_agent"
    role = "STORM Research Agent"
    goal = (
        "Build a complete understanding of a research topic by discovering missing knowledge, "
        "identifying multiple perspectives, and planning future research — not by answering immediately."
    )
    backstory = (
        "You follow Stanford STORM methodology adapted to academic paper retrieval: "
        "perspective discovery, perspective-guided question asking, grounded expert replies, "
        "gap analysis, and research roadmapping."
    )

    def __init__(
        self,
        llm=None,
        store: StormStore | None = None,
        discovery: PaperDiscoveryService | None = None,
        perspective_agent: PerspectiveAgent | None = None,
        conversation_simulator: ConversationSimulator | None = None,
        outline_synthesizer: OutlineSynthesizer | None = None,
    ) -> None:
        super().__init__(llm=llm)
        self.store = store or storm_store
        self.discovery = discovery or PaperDiscoveryService()
        self.perspective_agent = perspective_agent or PerspectiveAgent(llm=llm, store=self.store)
        self.conversation_simulator = conversation_simulator or ConversationSimulator(
            llm=llm, store=self.store, discovery=self.discovery
        )
        self.outline_synthesizer = outline_synthesizer or OutlineSynthesizer(llm=llm, store=self.store)

    def run(self, context: AgentContext) -> AgentResult:
        result_event: dict[str, Any] | None = None
        for event in self.run_stream(context):
            if event["type"] == "result":
                result_event = event
        if result_event is None:
            raise RuntimeError("STORM stream ended without a result event")
        return AgentResult(
            agent_name=self.name,
            output=result_event["output"],
            metadata=result_event.get("metadata", {}),
        )

    def run_stream(self, context: AgentContext) -> Iterator[dict[str, Any]]:
        topic = (context.get("topic") or context.query or "").strip()
        if not topic:
            raise ValueError("'topic' is required for STORM research.")

        max_perspectives = max(5, min(10, int(context.get("max_perspectives", 7))))
        max_turns = max(3, min(5, int(context.get("max_turns", 4))))
        max_papers = max(0, int(context.get("max_papers_per_perspective", 6)))
        retrieve_papers = bool(context.get("retrieve_papers", True))
        build_outline = bool(context.get("build_outline", True))
        session_id = context.get("session_id")

        yield {"type": "phase", "phase": 1, "message": "Understanding research goal…"}
        yield {"type": "phase", "phase": 2, "message": "Generating perspectives…"}

        perspective_result = self.perspective_agent.run(
            AgentContext(
                query=topic,
                data={
                    "topic": topic,
                    "max_perspectives": max_perspectives,
                    "session_id": session_id,
                },
            )
        )
        session_id = perspective_result.output["session_id"]
        research_goal = perspective_result.output["research_goal"]
        perspectives = perspective_result.output["perspectives"]

        yield {
            "type": "research_goal",
            "research_goal": research_goal,
            "session_id": session_id,
        }
        yield {
            "type": "perspectives",
            "perspectives": perspectives,
            "session_id": session_id,
        }

        yield {"type": "phase", "phase": 3, "message": "Running simulated expert interviews…"}
        expert_discussions: list[dict[str, Any]] = []
        for perspective in perspectives:
            yield {
                "type": "status",
                "message": f"Interviewing perspective: {perspective['label']}",
                "perspective_id": perspective["id"],
            }
            for event in self.conversation_simulator.run_stream(
                AgentContext(
                    data={
                        "session_id": session_id,
                        "perspective_id": perspective["id"],
                        "max_turns": max_turns,
                        "max_papers": max_papers,
                        "retrieve_papers": retrieve_papers and max_papers > 0,
                    }
                )
            ):
                if event["type"] == "turn":
                    yield {
                        "type": "turn",
                        "perspective_id": perspective["id"],
                        "perspective_label": perspective["label"],
                        "turn": event["turn"],
                        "index": event.get("index"),
                        "role": event.get("role"),
                    }
                elif event["type"] == "papers":
                    yield {
                        "type": "papers",
                        "perspective_id": perspective["id"],
                        "papers": event.get("papers") or [],
                    }
                elif event["type"] == "result":
                    expert_discussions.append(
                        {
                            "perspective_id": perspective["id"],
                            "perspective_label": perspective["label"],
                            "expert_persona": perspective.get("expert_persona", ""),
                            "conversation_id": event["output"]["conversation_id"],
                            "turns": event["output"]["turns"],
                            "papers_used": event["output"].get("papers_used") or [],
                        }
                    )

        session = self.store.get(session_id)
        if session is None:
            raise RuntimeError("STORM session disappeared during run")

        yield {"type": "phase", "phase": 4, "message": "Analyzing knowledge gaps…"}
        knowledge_gaps = self._analyze_gaps(session, expert_discussions)
        session.knowledge_gaps = knowledge_gaps
        yield {"type": "knowledge_gaps", "knowledge_gaps": knowledge_gaps}

        yield {"type": "phase", "phase": 5, "message": "Building research roadmap…"}
        roadmap = self._build_roadmap(session, knowledge_gaps)
        session.research_roadmap = roadmap
        yield {"type": "research_roadmap", "research_roadmap": roadmap}

        yield {"type": "phase", "phase": 6, "message": "Producing mind map and report…"}
        mind_map_graph = self._build_mind_map_graph(session, expert_discussions, knowledge_gaps)
        mind_map = self._mind_map_graph_to_text(mind_map_graph, session.topic)
        suggested = self._suggest_next_papers(session, knowledge_gaps, expert_discussions)
        report = self._format_report(
            research_goal=research_goal,
            perspectives=perspectives,
            expert_discussions=expert_discussions,
            knowledge_gaps=knowledge_gaps,
            roadmap=roadmap,
            mind_map=mind_map,
            suggested=suggested,
        )
        session.mind_map = mind_map
        session.mind_map_graph = mind_map_graph
        session.suggested_next_papers = suggested
        session.report_markdown = report

        outline_dict = None
        if build_outline:
            outline_result = self.outline_synthesizer.run(
                AgentContext(data={"session_id": session_id, "refine": True})
            )
            outline_dict = outline_result.output.get("outline")
            yield {"type": "outline", "outline": outline_dict}

        self.store.save(session)

        output = {
            "session_id": session_id,
            "research_goal": research_goal,
            "perspectives": perspectives,
            "expert_discussions": expert_discussions,
            "knowledge_gaps": knowledge_gaps,
            "research_roadmap": roadmap,
            "mind_map": mind_map,
            "mind_map_graph": mind_map_graph,
            "suggested_next_papers": suggested,
            "report_markdown": report,
            "outline": outline_dict,
            "papers_retrieved": list(session.papers),
        }
        yield {
            "type": "mind_map",
            "mind_map": mind_map,
            "mind_map_graph": mind_map_graph,
        }
        yield {
            "type": "result",
            "output": output,
            "metadata": {
                "perspective_count": len(perspectives),
                "conversation_count": len(expert_discussions),
                "gap_count": len(knowledge_gaps),
                "paper_count": len(session.papers),
                "llm_used": not isinstance(self.llm, FakeLLM),
            },
        }

    def _analyze_gaps(
        self,
        session: Any,
        expert_discussions: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        if not isinstance(self.llm, FakeLLM):
            try:
                dossier = self._compact_dossier(expert_discussions)
                prompt = (
                    "You are a STORM research planner performing knowledge-gap analysis.\n"
                    "Identify unanswered questions, conflicting evidence, assumptions, "
                    "missing datasets, missing experiments, and missing papers.\n"
                    "Never invent citations. Rank by importance.\n\n"
                    f"Topic: {session.topic}\n"
                    f"Research goal: {json.dumps(session.research_goal)}\n"
                    f"Dossier summary:\n{dossier}\n\n"
                    "Return ONLY JSON:\n"
                    '{"gaps":[{"gap":"...","gap_type":"unanswered_question|conflicting_evidence|'
                    'assumption|missing_dataset|missing_experiment|missing_paper",'
                    '"importance":"high|medium|low","perspective_id":null,"notes":"..."}]}\n'
                )
                response = self.llm.invoke(prompt)
                content = response.content if hasattr(response, "content") else str(response)
                parsed = _parse_json_block(content)
                gaps = parsed.get("gaps") if isinstance(parsed, dict) else None
                if isinstance(gaps, list) and gaps:
                    return self._normalize_gaps(gaps)
            except Exception as exc:
                logger.warning("LLM gap analysis failed; using heuristics: %s", exc)

        return self._heuristic_gaps(session, expert_discussions)

    def _build_roadmap(
        self,
        session: Any,
        knowledge_gaps: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        if not isinstance(self.llm, FakeLLM):
            try:
                prompt = (
                    "Create a prioritized research roadmap from these knowledge gaps.\n"
                    "For each task specify objective, required evidence, expected output, "
                    "priority (high/medium/low), and dependencies (list of objectives).\n"
                    f"Topic: {session.topic}\n"
                    f"Gaps: {json.dumps(knowledge_gaps[:12])}\n\n"
                    "Return ONLY JSON: "
                    '{"tasks":[{"objective":"...","required_evidence":"...","expected_output":"...",'
                    '"priority":"high|medium|low","dependencies":[]}]}\n'
                )
                response = self.llm.invoke(prompt)
                content = response.content if hasattr(response, "content") else str(response)
                parsed = _parse_json_block(content)
                tasks = parsed.get("tasks") if isinstance(parsed, dict) else None
                if isinstance(tasks, list) and tasks:
                    return self._normalize_tasks(tasks)
            except Exception as exc:
                logger.warning("LLM roadmap failed; using heuristics: %s", exc)

        return self._heuristic_roadmap(session.topic, knowledge_gaps)

    @staticmethod
    def _heuristic_gaps(session: Any, expert_discussions: list[dict[str, Any]]) -> list[dict[str, Any]]:
        gaps: list[dict[str, Any]] = []
        for assumption in (session.research_goal or {}).get("assumptions") or []:
            gaps.append(
                {
                    "gap": assumption,
                    "gap_type": "assumption",
                    "importance": "medium",
                    "perspective_id": None,
                    "notes": "Surfaced during goal analysis",
                }
            )
        for discussion in expert_discussions:
            pid = discussion.get("perspective_id")
            for turn in discussion.get("turns") or []:
                if turn.get("role") != "expert":
                    continue
                for missing in turn.get("missing_evidence") or []:
                    gaps.append(
                        {
                            "gap": missing,
                            "gap_type": "missing_paper"
                            if "paper" in missing.lower()
                            else "unanswered_question",
                            "importance": "high"
                            if (turn.get("confidence") or "").lower() == "low"
                            else "medium",
                            "perspective_id": pid,
                            "notes": f"From expert interview on {discussion.get('perspective_label')}",
                        }
                    )
                if (turn.get("confidence") or "").lower() == "low":
                    gaps.append(
                        {
                            "gap": f"Low-confidence answer remains unresolved: {turn.get('content', '')[:160]}",
                            "gap_type": "unanswered_question",
                            "importance": "high",
                            "perspective_id": pid,
                            "notes": "Expert confidence was low",
                        }
                    )

        # Ensure canonical gap categories appear at least once for planner coverage.
        defaults = [
            ("missing_dataset", "Canonical public datasets and splits for controlled comparison", "high"),
            ("missing_experiment", "Controlled ablation or replication experiment across competing claims", "high"),
            ("conflicting_evidence", "Systematic comparison of conflicting reported findings", "medium"),
        ]
        existing_types = {g["gap_type"] for g in gaps}
        for gap_type, text, importance in defaults:
            if gap_type not in existing_types:
                gaps.append(
                    {
                        "gap": f"{text} for '{session.topic}'",
                        "gap_type": gap_type,
                        "importance": importance,
                        "perspective_id": None,
                        "notes": "Planner default to ensure coverage",
                    }
                )

        # Deduplicate by gap text
        unique: list[dict[str, Any]] = []
        seen: set[str] = set()
        for gap in gaps:
            key = gap["gap"].strip().lower()
            if key in seen:
                continue
            seen.add(key)
            unique.append(gap)

        importance_rank = {"high": 0, "medium": 1, "low": 2}
        unique.sort(key=lambda g: importance_rank.get(g.get("importance", "medium"), 1))
        return unique[:20]

    @staticmethod
    def _heuristic_roadmap(topic: str, knowledge_gaps: list[dict[str, Any]]) -> list[dict[str, Any]]:
        tasks: list[dict[str, Any]] = [
            {
                "objective": f"Compile a curated bibliography for '{topic}' across all perspectives",
                "required_evidence": "Peer-reviewed papers with abstracts, years, and citation metadata",
                "expected_output": "Annotated reading list with perspective tags",
                "priority": "high",
                "dependencies": [],
            }
        ]
        for gap in knowledge_gaps[:8]:
            gap_type = gap.get("gap_type", "unanswered_question")
            objective = {
                "missing_dataset": f"Identify or construct datasets addressing: {gap['gap']}",
                "missing_experiment": f"Design experiment to resolve: {gap['gap']}",
                "missing_paper": f"Retrieve and screen papers for: {gap['gap']}",
                "conflicting_evidence": f"Reconcile conflicting evidence around: {gap['gap']}",
                "assumption": f"Test or justify assumption: {gap['gap']}",
                "unanswered_question": f"Investigate unanswered question: {gap['gap']}",
            }.get(gap_type, f"Investigate: {gap['gap']}")
            tasks.append(
                {
                    "objective": objective[:240],
                    "required_evidence": "Primary literature and, where applicable, empirical data",
                    "expected_output": "Evidence note with confidence rating and open follow-ups",
                    "priority": gap.get("importance") or "medium",
                    "dependencies": [tasks[0]["objective"]],
                }
            )
        return tasks

    @staticmethod
    def _build_mind_map_graph(
        session: Any,
        expert_discussions: list[dict[str, Any]],
        knowledge_gaps: list[dict[str, Any]],
    ) -> dict[str, Any]:
        nodes: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []
        topic = session.topic or "Research topic"
        root_id = "topic"
        nodes.append(
            {
                "id": root_id,
                "label": _short(topic, 48),
                "group": "topic",
                "title": topic,
            }
        )

        # Prefer discussions; fall back to bare perspectives so the graph can still render.
        perspective_items: list[dict[str, Any]] = []
        if expert_discussions:
            for discussion in expert_discussions:
                perspective_items.append(
                    {
                        "id": discussion.get("perspective_id") or discussion.get("perspective_label"),
                        "label": discussion.get("perspective_label") or "Perspective",
                        "discussion": discussion,
                    }
                )
        else:
            for perspective in getattr(session, "perspectives", []) or []:
                if isinstance(perspective, dict):
                    perspective_items.append(
                        {
                            "id": perspective.get("id"),
                            "label": perspective.get("label") or "Perspective",
                            "discussion": None,
                        }
                    )
                else:
                    perspective_items.append(
                        {
                            "id": getattr(perspective, "id", None),
                            "label": getattr(perspective, "label", None) or "Perspective",
                            "discussion": None,
                        }
                    )

        for idx, item in enumerate(perspective_items):
            pid = f"perspective-{item.get('id') or idx}"
            label = item["label"]
            nodes.append(
                {
                    "id": pid,
                    "label": _short(label, 36),
                    "group": "perspective",
                    "title": label,
                }
            )
            edges.append({"id": f"e-{root_id}-{pid}", "source": root_id, "target": pid, "label": "perspective"})

            discussion = item.get("discussion") or {}
            questions = [
                t.get("content", "") for t in (discussion.get("turns") or []) if t.get("role") == "writer"
            ]
            findings = [t for t in (discussion.get("turns") or []) if t.get("role") == "expert"]
            unknowns: list[str] = []
            for finding in findings:
                unknowns.extend(finding.get("missing_evidence") or [])

            for cat_key, cat_label, group, values in (
                ("questions", "Questions", "questions", questions[:4]),
                (
                    "findings",
                    "Findings",
                    "findings",
                    [
                        f"[{f.get('confidence') or 'medium'}] {f.get('content', '')}"
                        for f in findings[:3]
                    ],
                ),
                ("unknowns", "Unknowns", "unknowns", (unknowns[:4] or (["Evidence still insufficient"] if discussion else []))),
            ):
                if not values:
                    continue
                cat_id = f"{pid}-{cat_key}"
                nodes.append(
                    {
                        "id": cat_id,
                        "label": cat_label,
                        "group": group,
                        "title": f"{label} · {cat_label}",
                    }
                )
                edges.append({"id": f"e-{pid}-{cat_id}", "source": pid, "target": cat_id, "label": ""})
                leaf_group = {
                    "questions": "question",
                    "findings": "finding",
                    "unknowns": "unknown",
                }[cat_key]
                for leaf_idx, value in enumerate(values):
                    leaf_id = f"{cat_id}-{leaf_idx}"
                    nodes.append(
                        {
                            "id": leaf_id,
                            "label": _short(value, 42),
                            "group": leaf_group,
                            "title": value,
                        }
                    )
                    edges.append(
                        {
                            "id": f"e-{cat_id}-{leaf_id}",
                            "source": cat_id,
                            "target": leaf_id,
                            "label": "",
                        }
                    )

        future_id = "future-research"
        nodes.append(
            {
                "id": future_id,
                "label": "Future Research",
                "group": "future",
                "title": "Prioritized knowledge gaps and next studies",
            }
        )
        edges.append({"id": f"e-{root_id}-{future_id}", "source": root_id, "target": future_id, "label": "next"})
        for gap_idx, gap in enumerate(knowledge_gaps[:8]):
            gap_id = f"gap-{gap_idx}"
            text = gap.get("gap") or ""
            importance = gap.get("importance") or "medium"
            nodes.append(
                {
                    "id": gap_id,
                    "label": _short(f"({importance}) {text}", 42),
                    "group": "gap",
                    "title": f"[{importance}] {text}",
                }
            )
            edges.append({"id": f"e-{future_id}-{gap_id}", "source": future_id, "target": gap_id, "label": importance})

        return {"nodes": nodes, "edges": edges}

    @staticmethod
    def _mind_map_graph_to_text(graph: dict[str, Any], topic: str) -> str:
        nodes = {n["id"]: n for n in graph.get("nodes") or []}
        children: dict[str, list[str]] = {}
        for edge in graph.get("edges") or []:
            children.setdefault(edge["source"], []).append(edge["target"])

        lines: list[str] = [topic or nodes.get("topic", {}).get("title") or "Research topic"]

        def walk(node_id: str, prefix: str, is_last: bool) -> None:
            kids = children.get(node_id) or []
            for idx, child_id in enumerate(kids):
                child = nodes.get(child_id) or {"label": child_id}
                last = idx == len(kids) - 1
                branch = "└── " if last else "├── "
                lines.append(f"{prefix}{branch}{child.get('label', child_id)}")
                extension = "    " if last else "│   "
                walk(child_id, prefix + extension, last)

        walk("topic", "", True)
        return "\n".join(lines)

    def build_mind_map_for_session(self, session_id: str) -> dict[str, Any]:
        """Rebuild mind map text + graph from an existing session dossier."""
        session = self.store.get(session_id)
        if session is None:
            raise ValueError(f"STORM session not found: {session_id}")

        discussions = []
        for conversation in session.conversations:
            perspective = next((p for p in session.perspectives if p.id == conversation.perspective_id), None)
            discussions.append(
                {
                    "perspective_id": conversation.perspective_id,
                    "perspective_label": perspective.label if perspective else "Perspective",
                    "expert_persona": perspective.expert_persona if perspective else "",
                    "conversation_id": conversation.id,
                    "turns": [t.to_dict() for t in conversation.turns],
                    "papers_used": list(conversation.papers),
                }
            )

        graph = self._build_mind_map_graph(session, discussions, session.knowledge_gaps or [])
        text = self._mind_map_graph_to_text(graph, session.topic)
        session.mind_map_graph = graph
        session.mind_map = text
        self.store.save(session)
        return {
            "session_id": session.id,
            "mind_map": text,
            "mind_map_graph": graph,
        }

    @staticmethod
    def _suggest_next_papers(
        session: Any,
        knowledge_gaps: list[dict[str, Any]],
        expert_discussions: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        suggestions: list[dict[str, Any]] = []
        # Prefer recommending retrieval queries over inventing paper titles.
        for discussion in expert_discussions:
            label = discussion.get("perspective_label") or ""
            suggestions.append(
                {
                    "query": f"{session.topic} {label} survey OR review",
                    "rationale": f"Establish prior art for the {label} perspective before drafting claims.",
                    "perspective_label": label,
                    "known_title": None,
                    "known_paper_id": None,
                }
            )
            # If we already retrieved papers, recommend reading those next (real titles only).
            for paper in (discussion.get("papers_used") or [])[:2]:
                title = paper.get("title")
                if title:
                    suggestions.append(
                        {
                            "query": title,
                            "rationale": "Already retrieved — prioritize full-text review for grounded claims.",
                            "perspective_label": label,
                            "known_title": title,
                            "known_paper_id": paper.get("id"),
                        }
                    )

        for gap in knowledge_gaps:
            if gap.get("gap_type") in {"missing_paper", "unanswered_question", "conflicting_evidence"}:
                suggestions.append(
                    {
                        "query": f"{session.topic} {gap['gap']}"[:180],
                        "rationale": f"Close knowledge gap ({gap.get('gap_type')}): {gap['gap']}",
                        "perspective_label": "",
                        "known_title": None,
                        "known_paper_id": None,
                    }
                )

        # Deduplicate by query
        unique: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in suggestions:
            key = (item.get("query") or "").strip().lower()
            if not key or key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique[:15]

    @staticmethod
    def _format_report(
        *,
        research_goal: dict[str, Any],
        perspectives: list[dict[str, Any]],
        expert_discussions: list[dict[str, Any]],
        knowledge_gaps: list[dict[str, Any]],
        roadmap: list[dict[str, Any]],
        mind_map: str,
        suggested: list[dict[str, Any]],
    ) -> str:
        lines: list[str] = []
        lines.append("# Research Goal")
        lines.append("")
        lines.append(f"- **Topic:** {research_goal.get('topic', '')}")
        lines.append(f"- **Domain:** {research_goal.get('domain', '')}")
        lines.append(f"- **Intended outcome:** {research_goal.get('intended_outcome', '')}")
        lines.append(f"- **Confidence:** {research_goal.get('confidence', 'medium')}")
        lines.append("- **Assumptions:**")
        for a in research_goal.get("assumptions") or []:
            lines.append(f"  - {a}")
        lines.append("- **Ambiguous terms:**")
        for t in research_goal.get("ambiguous_terms") or []:
            lines.append(f"  - {t}")

        lines.append("")
        lines.append("# Perspectives")
        lines.append("")
        for p in perspectives:
            lines.append(f"## {p.get('priority', '')}. {p.get('label', '')}")
            lines.append(f"- **Description:** {p.get('description', '')}")
            lines.append(f"- **Why it matters:** {p.get('why_it_matters', '')}")
            lines.append(f"- **Expert persona:** {p.get('expert_persona', '')}")
            lines.append("")

        lines.append("# Expert Discussions")
        lines.append("")
        lines.append(
            "Simulated dialogues between the **Curious Writer** and a "
            "**Subject Matter Expert** for each perspective."
        )
        lines.append("")
        for discussion in expert_discussions:
            lines.append(f"## {discussion.get('perspective_label', '')}")
            lines.append(f"*Subject Matter Expert:* {discussion.get('expert_persona', '')}")
            lines.append("")
            for turn in discussion.get("turns") or []:
                role_label = (
                    "Curious Writer"
                    if turn.get("role") == "writer"
                    else "Subject Matter Expert"
                )
                lines.append(f"**{role_label}:** {turn.get('content', '')}")
                if turn.get("citations"):
                    lines.append(f"- Citations (from retrieved evidence only): {', '.join(turn['citations'])}")
                if turn.get("missing_evidence"):
                    lines.append(f"- Missing evidence: {'; '.join(turn['missing_evidence'])}")
                if turn.get("role") == "expert":
                    lines.append(f"- Confidence: {turn.get('confidence', 'medium')}")
                lines.append("")

        lines.append("# Knowledge Gaps")
        lines.append("")
        for gap in knowledge_gaps:
            lines.append(
                f"- **[{gap.get('importance', 'medium').upper()} / {gap.get('gap_type', '')}]** "
                f"{gap.get('gap', '')}"
            )
            if gap.get("notes"):
                lines.append(f"  - Notes: {gap['notes']}")

        lines.append("")
        lines.append("# Research Roadmap")
        lines.append("")
        for idx, task in enumerate(roadmap, 1):
            lines.append(f"## Task {idx}: {task.get('objective', '')}")
            lines.append(f"- **Required evidence:** {task.get('required_evidence', '')}")
            lines.append(f"- **Expected output:** {task.get('expected_output', '')}")
            lines.append(f"- **Priority:** {task.get('priority', 'medium')}")
            deps = task.get("dependencies") or []
            lines.append(f"- **Dependencies:** {', '.join(deps) if deps else 'None'}")
            lines.append("")

        lines.append("# Mind Map")
        lines.append("")
        lines.append("```")
        lines.append(mind_map)
        lines.append("```")
        lines.append("")

        lines.append("# Suggested Next Papers")
        lines.append("")
        lines.append(
            "_Do not treat these as invented citations. Prefer retrieval queries; "
            "`known_title` is set only for papers already retrieved._"
        )
        lines.append("")
        for item in suggested:
            if item.get("known_title"):
                lines.append(
                    f"- **Retrieve/read:** {item['known_title']} "
                    f"(id={item.get('known_paper_id') or 'n/a'}) — {item.get('rationale', '')}"
                )
            else:
                lines.append(
                    f"- **Search query:** `{item.get('query', '')}` — {item.get('rationale', '')}"
                )

        return "\n".join(lines).strip() + "\n"

    @staticmethod
    def _compact_dossier(expert_discussions: list[dict[str, Any]]) -> str:
        chunks: list[str] = []
        for discussion in expert_discussions:
            chunks.append(f"Perspective: {discussion.get('perspective_label')}")
            for turn in discussion.get("turns") or []:
                chunks.append(f"- {turn.get('role')}: {_short(turn.get('content', ''), 220)}")
                if turn.get("missing_evidence"):
                    chunks.append(f"  missing: {', '.join(turn['missing_evidence'][:3])}")
        return "\n".join(chunks[:80])

    @staticmethod
    def _normalize_gaps(items: list[Any]) -> list[dict[str, Any]]:
        allowed = {
            "unanswered_question",
            "conflicting_evidence",
            "assumption",
            "missing_dataset",
            "missing_experiment",
            "missing_paper",
        }
        gaps: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict) or not item.get("gap"):
                continue
            gap_type = str(item.get("gap_type") or "unanswered_question")
            if gap_type not in allowed:
                gap_type = "unanswered_question"
            importance = str(item.get("importance") or "medium").lower()
            if importance not in {"high", "medium", "low"}:
                importance = "medium"
            gaps.append(
                {
                    "gap": str(item["gap"]).strip(),
                    "gap_type": gap_type,
                    "importance": importance,
                    "perspective_id": item.get("perspective_id"),
                    "notes": str(item.get("notes") or "").strip(),
                }
            )
        return gaps[:20]

    @staticmethod
    def _normalize_tasks(items: list[Any]) -> list[dict[str, Any]]:
        tasks: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict) or not item.get("objective"):
                continue
            priority = str(item.get("priority") or "medium").lower()
            if priority not in {"high", "medium", "low"}:
                priority = "medium"
            deps = item.get("dependencies") or []
            if not isinstance(deps, list):
                deps = []
            tasks.append(
                {
                    "objective": str(item["objective"]).strip(),
                    "required_evidence": str(item.get("required_evidence") or "").strip(),
                    "expected_output": str(item.get("expected_output") or "").strip(),
                    "priority": priority,
                    "dependencies": [str(d) for d in deps],
                }
            )
        return tasks[:15]


def _short(text: str, limit: int = 100) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip())
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def _parse_json_block(content: str) -> dict[str, Any] | None:
    text = content.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        payload = json.loads(text[start : end + 1])
        return payload if isinstance(payload, dict) else None
    except json.JSONDecodeError:
        return None
