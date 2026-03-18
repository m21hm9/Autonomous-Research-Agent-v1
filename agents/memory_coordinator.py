from __future__ import annotations

from typing import Any, Dict, List
from uuid import UUID

from agents.base_agent import AgentResult, BaseAgent
from database.supabase_client import get_supabase


class MemoryCoordinator(BaseAgent):
    def __init__(self):
        super().__init__("MEMORY_COORDINATOR")

    async def get_short_term_memory(self, session_id: str) -> Dict[str, Any]:
        sb = get_supabase()
        res = sb.table("sessions").select("*").eq("id", session_id).single().execute()
        return res.data or {}

    async def get_long_term_memory(self, user_id: str) -> Dict[str, Any]:
        sb = get_supabase()
        user = sb.table("users").select("*").eq("id", user_id).single().execute().data or {}
        prefs = (
            sb.table("user_preferences").select("*").eq("user_id", user_id).single().execute().data or {}
        )
        return {"user": user, "preferences": prefs}

    async def get_interaction_memory(self, user_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        sb = get_supabase()
        res = (
            sb.table("user_paper_interactions")
            .select("*")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return res.data or []

    async def get_domain_knowledge(
        self, query_embedding: list[float], match_threshold: float = 0.30, match_count: int = 20
    ) -> List[Dict[str, Any]]:
        sb = get_supabase()
        res = (
            sb.rpc(
                "match_papers",
                {"query_embedding": query_embedding, "match_threshold": match_threshold, "match_count": match_count},
            )
            .execute()
        )
        return res.data or []

    async def upsert_session(self, session: Dict[str, Any]) -> Dict[str, Any]:
        sb = get_supabase()
        res = sb.table("sessions").upsert(session).execute()
        return (res.data or [{}])[0]

    async def insert_interaction(self, interaction: Dict[str, Any]) -> Dict[str, Any]:
        sb = get_supabase()
        res = sb.table("user_paper_interactions").insert(interaction).execute()
        return (res.data or [{}])[0]

    async def run(self, payload: Dict[str, Any]) -> AgentResult:
        # Not used as a "single shot" agent; this class exposes helper methods.
        return AgentResult(ok=True, data={"prompt_loaded": True})

