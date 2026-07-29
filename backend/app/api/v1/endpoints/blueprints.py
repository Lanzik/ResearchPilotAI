from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.agents.base import AgentContext
from app.agents.llm import get_llm
from app.agents.style_blueprint_agent import StyleBlueprintAgent
from app.agents.writing_agent import WritingAgent
from app.schemas.blueprints import (
    PaperBlueprintCreate,
    PaperBlueprintResponse,
    SectionBriefSchema,
    StyleBlueprintCreate,
    StyleBlueprintResponse,
)
from app.services.blueprint_store import (
    BlueprintStore,
    PaperBlueprintStore,
    ReferencePaper,
    blueprint_store,
    paper_blueprint_store,
)

router = APIRouter(prefix="/blueprints", tags=["blueprints"])


def get_blueprint_store() -> BlueprintStore:
    return blueprint_store


def get_paper_blueprint_store() -> PaperBlueprintStore:
    return paper_blueprint_store


def get_writing_agent(
    store: PaperBlueprintStore = Depends(get_paper_blueprint_store),
) -> WritingAgent:
    return WritingAgent(llm=get_llm(), store=store)


def get_style_blueprint_agent(
    store: BlueprintStore = Depends(get_blueprint_store),
) -> StyleBlueprintAgent:
    return StyleBlueprintAgent(llm=get_llm(), store=store)


@router.post("/style", response_model=StyleBlueprintResponse, status_code=201)
def create_style_blueprint(
    request: StyleBlueprintCreate,
    agent: StyleBlueprintAgent = Depends(get_style_blueprint_agent),
) -> StyleBlueprintResponse:
    """Analyse a set of papers and generate an author style blueprint."""
    papers_dicts = [p.model_dump() for p in request.papers]
    context = AgentContext(
        query=request.author_name,
        data={
            "author_id": request.author_id,
            "author_name": request.author_name,
            "papers": papers_dicts,
        },
    )
    result = agent.run(context)
    bp = result.output["blueprint"]
    return StyleBlueprintResponse(
        blueprint_id=result.output["blueprint_id"],
        author_id=bp["author_id"],
        author_name=bp["author_name"],
        paper_ids=bp["paper_ids"],
        section_patterns=bp["section_patterns"],
        tone=bp["tone"],
        contribution_framing=bp["contribution_framing"],
        citation_style_notes=bp["citation_style_notes"],
        sample_phrases=bp["sample_phrases"],
        keywords=bp["keywords"],
        reference_papers=bp.get("reference_papers", []),
        metadata=bp.get("metadata", {}),
    )


@router.get("/style/{blueprint_id}", response_model=StyleBlueprintResponse)
def get_style_blueprint(
    blueprint_id: str,
    store: BlueprintStore = Depends(get_blueprint_store),
) -> StyleBlueprintResponse:
    """Retrieve a previously created style blueprint by ID."""
    bp = store.get(blueprint_id)
    if bp is None:
        raise HTTPException(status_code=404, detail=f"Blueprint '{blueprint_id}' not found.")
    return StyleBlueprintResponse(
        blueprint_id=bp.id,
        author_id=bp.author_id,
        author_name=bp.author_name,
        paper_ids=bp.paper_ids,
        section_patterns=bp.section_patterns,
        tone=bp.tone,
        contribution_framing=bp.contribution_framing,
        citation_style_notes=bp.citation_style_notes,
        sample_phrases=bp.sample_phrases,
        keywords=bp.keywords,
        reference_papers=[
            {
                "paper_id": paper.paper_id,
                "title": paper.title,
                "authors": paper.authors,
                "year": paper.year,
                "url": paper.url,
            }
            for paper in bp.reference_papers
        ],
        metadata=bp.metadata,
    )


# ------------------------------------------------------------------ #
# Paper blueprint (outline)                                           #
# ------------------------------------------------------------------ #

@router.post("/paper", response_model=PaperBlueprintResponse, status_code=201)
def create_paper_blueprint(
    request: PaperBlueprintCreate,
    agent: WritingAgent = Depends(get_writing_agent),
) -> PaperBlueprintResponse:
    """Generate a paper outline aligned with an author's style blueprint."""
    context = AgentContext(
        query=request.topic,
        data={
            "topic": request.topic,
            "claims": request.claims,
            "target_venue": request.target_venue,
            "author_name": request.author_name,
            "style_blueprint_id": request.style_blueprint_id,
            "style_blueprint": request.style_blueprint,
            "reference_papers": [paper.model_dump() for paper in request.reference_papers],
        },
    )
    result = agent.run(context)
    bp = result.output["blueprint"]
    return PaperBlueprintResponse(
        blueprint_id=result.output["blueprint_id"],
        style_blueprint_id=bp["style_blueprint_id"],
        author_name=bp["author_name"],
        topic=bp["topic"],
        claims=bp["claims"],
        target_venue=bp["target_venue"],
        sections=[SectionBriefSchema(**s) for s in bp["sections"]],
        reference_papers=bp.get("reference_papers", []),
        metadata=bp.get("metadata", {}),
    )


@router.get("/paper/{blueprint_id}", response_model=PaperBlueprintResponse)
def get_paper_blueprint(
    blueprint_id: str,
    store: PaperBlueprintStore = Depends(get_paper_blueprint_store),
) -> PaperBlueprintResponse:
    """Retrieve a previously created paper blueprint by ID."""
    bp = store.get(blueprint_id)
    if bp is None:
        raise HTTPException(status_code=404, detail=f"Paper blueprint '{blueprint_id}' not found.")
    return PaperBlueprintResponse(
        blueprint_id=bp.id,
        style_blueprint_id=bp.style_blueprint_id,
        author_name=bp.author_name,
        topic=bp.topic,
        claims=bp.claims,
        target_venue=bp.target_venue,
        sections=[
            SectionBriefSchema(name=s.name, brief=s.brief, word_target=s.word_target)
            for s in bp.sections
        ],
        reference_papers=[
            {
                "paper_id": paper.paper_id,
                "title": paper.title,
                "authors": paper.authors,
                "year": paper.year,
                "url": paper.url,
            }
            for paper in bp.reference_papers
        ],
        metadata=bp.metadata,
    )
