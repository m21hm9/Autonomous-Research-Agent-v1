from __future__ import annotations

from typing import Any, Dict, List

from agents.base_agent import AgentResult, BaseAgent


class ReflectionAgent(BaseAgent):
    def __init__(self):
        super().__init__("REFLECTION_AGENT")

    async def run(self, payload: Dict[str, Any]) -> AgentResult:
        ranked = payload.get("ranked_papers") or []
        enhanced_queries = payload.get("enhanced_queries") or []
        search_parameters = payload.get("search_parameters") or {}

        top20 = ranked[:20]
        avg_rel = 0.0
        if top20:
            avg_rel = sum([float(p.get("score_components", {}).get("relevance", 0.0)) for p in top20]) / len(top20)

        venues = set()
        years = set()
        authors = set()
        for p in top20:
            data = p.get("paper_data") or {}
            if data.get("venue"):
                venues.add(str(data.get("venue")))
            if data.get("year"):
                years.add(int(data.get("year")))
            for a in (data.get("authors") or [])[:5]:
                authors.add(a)

        coverage = min(1.0, (len(venues) / 8.0) * 0.5 + (len(years) / 6.0) * 0.25 + (len(authors) / 40.0) * 0.25)
        diversity = min(1.0, len(venues) / 10.0)

        quality_score = min(1.0, max(0.0, avg_rel))
        coverage_score = float(max(0.0, min(coverage, 1.0)))
        diversity_score = float(max(0.0, min(diversity, 1.0)))
        expertise_match = 0.85  # placeholder; can be improved by using user_profile expertise

        gaps = []
        if quality_score < 0.7:
            gaps.append("Low average relevance in top results.")
        if coverage_score < 0.6:
            gaps.append("Low venue/author/year coverage in top results.")
        if diversity_score < 0.5:
            gaps.append("Low diversity in top results (venues/methods clustered).")

        decision = "finalize"
        if quality_score < 0.7 or coverage_score < 0.6 or diversity_score < 0.5:
            decision = "refine"

        refinements = {
            "modify_queries": [],
            "new_perspectives": [],
            "parameter_updates": {},
        }
        if decision == "refine":
            refinements["modify_queries"] = [
                "Add a key missing term from extracted concepts.",
                "Exclude generic terms like survey if over-represented.",
            ]
            refinements["new_perspectives"] = [
                "benchmark studies",
                "comparative analyses",
                "systems/hardware-aware designs",
            ]
            yr = search_parameters.get("year_range") or []
            if len(yr) == 2:
                refinements["parameter_updates"]["year_range"] = [max(yr[0], yr[1] - 2), yr[1]]
            refinements["parameter_updates"]["min_citations"] = max(int(search_parameters.get("min_citations") or 0), 5)

        out = {
            "evaluation": {
                "quality_score": float(quality_score),
                "coverage_score": float(coverage_score),
                "diversity_score": float(diversity_score),
                "expertise_match": float(expertise_match),
                "metrics": {
                    "avg_relevance": float(avg_rel),
                    "unique_venues": len(venues),
                    "year_range": [min(years), max(years)] if years else None,
                    "methodology_types": [],
                },
            },
            "gaps_identified": gaps,
            "suggested_refinements": refinements,
            "decision": decision,
            "confidence": 0.75 if decision == "refine" else 0.85,
            "reasoning": "Heuristic evaluation of top-ranked papers based on relevance and coverage.",
        }
        return AgentResult(ok=True, data=out)

