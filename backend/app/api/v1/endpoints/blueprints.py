from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.agents.base import AgentContext
from app.agents.llm import get_llm
from app.agents.style_blueprint_agent import StyleBlueprintAgent
from app.schemas.blueprints import StyleBlueprintCreate, StyleBlueprintResponse
from app.services.blueprint_store import BlueprintStore, blueprint_store

router = APIRouter(prefix="/blueprints", tags=["blueprints"])


def get_blueprint_store() -> BlueprintStore:
    return blueprint_store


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
        metadata=bp.metadata,
    )
