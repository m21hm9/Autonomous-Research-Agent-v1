from __future__ import annotations

from typing import Any, Dict

from agents.base_agent import AgentResult, BaseAgent


class InsightSynthesisAgent(BaseAgent):
    def __init__(self):
        super().__init__("INSIGHT_SYNTHESIS_AGENT")

    async def run(self, payload: Dict[str, Any]) -> AgentResult:
        user_profile = payload.get("user_profile") or {}
        expertise = (user_profile.get("expertise_level") or "intermediate").lower()
        if expertise not in {"beginner", "intermediate", "expert"}:
            expertise = "intermediate"

        paper_analysis = payload.get("paper_analysis") or {}
        citation_analysis = payload.get("citation_analysis") or {}
        correlation_analysis = payload.get("correlation_analysis") or {}

        pid = paper_analysis.get("paper_id") or payload.get("paper_id")

        out = {
            "paper_id": pid,
            "personalized_insights": {
                "executive_summary": (
                    "Personalized synthesis is available once full-text analysis and citation context are connected. "
                    "This run summarizes available metadata and links next steps."
                ),
                "key_contributions": [],
                "methodology_analysis": {expertise: "Not available without full text."},
                "results_analysis": {"key_findings": []},
                "citation_insights": {"summary": "Citation context not populated yet."},
                "personalized_connections": {"to_your_previous_readings": [], "to_your_research_interests": []},
                "limitations": [{"limitation": "No PDF ingestion / section parsing yet.", "practical_impact": "Limits depth."}],
                "practical_implications": [],
                "future_directions": [],
                "related_papers": payload.get("related_papers") or [],
                "visualization_data": {},
            },
            "synthesis_metadata": {
                "user_expertise_applied": expertise,
                "personalization_features_used": ["expertise"],
                "confidence_aggregate": 0.7,
                "generation_time": None,
            },
        }
        return AgentResult(ok=True, data=out)

