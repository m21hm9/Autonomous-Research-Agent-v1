from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from agents.system_orchestrator import SystemOrchestrator


router = APIRouter(prefix="/api")
orch = SystemOrchestrator()


class SearchRequest(BaseModel):
    user_query: str
    user_email: str | None = None
    session_id: str | None = None


class SearchResponse(BaseModel):
    user_id: str
    session_id: str
    phase1: Dict[str, Any]


class AnalyzeRequest(BaseModel):
    user_id: str
    session_id: str
    paper_ids: List[str] = Field(default_factory=list)


@router.post("/search", response_model=SearchResponse)
async def search(req: SearchRequest) -> SearchResponse:
    user = await orch.ensure_user(req.user_email)
    session = None
    if req.session_id:
        # If session id is provided, we don't hard-validate here; orchestrator uses it as context.
        session = {"id": req.session_id, "user_id": str(user["id"])}
    else:
        session = await orch.create_session(str(user["id"]), current_query=req.user_query)

    phase1 = await orch.phase1_search_and_discovery(req.user_query, user, session)
    return SearchResponse(user_id=str(user["id"]), session_id=str(session["id"]), phase1=phase1)


@router.post("/analyze")
async def analyze(req: AnalyzeRequest) -> Dict[str, Any]:
    if not req.paper_ids:
        raise HTTPException(status_code=400, detail="paper_ids required")
    return await orch.analyze_selected(req.user_id, req.session_id, req.paper_ids)

