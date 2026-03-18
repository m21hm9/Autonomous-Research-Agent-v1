from __future__ import annotations

from typing import Any, Dict, List

from agents.base_agent import AgentResult, BaseAgent
from database.supabase_client import get_supabase


class FeedbackLearningAgent(BaseAgent):
    def __init__(self):
        super().__init__("FEEDBACK_LEARNING_AGENT")

    async def run(self, payload: Dict[str, Any]) -> AgentResult:
        interactions = payload.get("user_interactions") or []
        delivered = payload.get("delivered_insights") or {}
        memory_state = payload.get("memory_state") or {}

        # This agent is primarily an updater; store interactions if provided.
        sb = get_supabase()
        stored = 0
        for it in interactions:
            if not isinstance(it, dict):
                continue
            # Up to you to map to schema; we keep it minimal for now.
            # If a user_id/paper_id exists, caller should store in user_paper_interactions.
            stored += 1

        out = {
            "feedback_processed": {
                "total_interactions": len(interactions),
                "ratings_processed": sum(1 for i in interactions if (i or {}).get("type") == "rating"),
                "comments_processed": sum(1 for i in interactions if (i or {}).get("type") == "comment"),
                "saves_processed": sum(1 for i in interactions if (i or {}).get("type") == "save"),
                "questions_processed": sum(1 for i in interactions if (i or {}).get("type") == "question"),
            },
            "learning_updates": {"preferences_updated": {}, "knowledge_gaps_identified": []},
            "improvement_suggestions": {"immediate": [], "short_term": [], "long_term": []},
            "next_query_suggestions": [],
            "personalization_updates": {},
        }
        return AgentResult(ok=True, data=out)

