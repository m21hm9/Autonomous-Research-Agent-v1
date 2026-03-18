from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

import numpy as np

from agents.base_agent import AgentResult, BaseAgent


def _cosine(a: List[float] | None, b: List[float] | None) -> float:
    if not a or not b:
        return 0.0
    va = np.array(a, dtype=np.float32)
    vb = np.array(b, dtype=np.float32)
    den = (np.linalg.norm(va) * np.linalg.norm(vb)) + 1e-12
    return float(np.dot(va, vb) / den)


class PaperRankingAgent(BaseAgent):
    def __init__(self):
        super().__init__("PAPER_RANKING_AGENT")

    async def run(self, payload: Dict[str, Any]) -> AgentResult:
        papers = payload.get("papers") or []
        user_profile = payload.get("user_profile") or {}
        prefs = payload.get("preferences") or {}
        query_embedding = payload.get("query_embedding")
        interaction_history = payload.get("interaction_history") or []

        max_citations = max([int(p.get("citation_count") or 0) for p in papers] + [1])
        current_year = datetime.utcnow().year

        venue_weights = (prefs.get("venue_weights") or {}) if isinstance(prefs.get("venue_weights"), dict) else {}
        author_weights = (prefs.get("author_weights") or {}) if isinstance(prefs.get("author_weights"), dict) else {}
        topic_weights = (prefs.get("topic_weights") or {}) if isinstance(prefs.get("topic_weights"), dict) else {}
        keyword_blacklist = set([k.lower() for k in (prefs.get("keyword_blacklist") or []) if isinstance(k, str)])

        def personalization_score(p: Dict[str, Any]) -> float:
            # simple: boost if title contains weighted topics; penalize blacklist keywords
            t = (p.get("title") or "").lower()
            if any(b in t for b in keyword_blacklist):
                return 0.0
            score = 0.5
            for topic, w in list(topic_weights.items())[:25]:
                if isinstance(topic, str) and topic.lower() in t:
                    score += float(w) * 0.02
            return float(max(0.0, min(score, 1.0)))

        ranked = []
        for p in papers:
            rel = float(p.get("relevance_score") or 0.0)
            if "embedding" in p and query_embedding:
                rel = _cosine(query_embedding, p.get("embedding"))
            citation = min((int(p.get("citation_count") or 0) / max_citations), 1.0)
            year = p.get("year") or current_year
            recency = 1.0 - ((current_year - int(year)) / 10.0)
            recency = float(max(0.0, min(recency, 1.0)))
            venue = p.get("venue") or "unknown"
            venue_score = float(venue_weights.get(venue, 0.5))
            authors = p.get("authors") or []
            if authors:
                author_score = float(
                    sum([float(author_weights.get(a, 0.5)) for a in authors[:5]]) / min(5, len(authors))
                )
                author_score = max(0.0, min(author_score, 1.0))
            else:
                author_score = 0.5
            pers = personalization_score(p)

            total = (
                (rel * 0.30)
                + (citation * 0.20)
                + (recency * 0.15)
                + (venue_score * 0.15)
                + (author_score * 0.10)
                + (pers * 0.10)
            )

            explanation = (
                f"Relevance {rel:.2f}, citations {int(p.get('citation_count') or 0)}, year {year}, venue {venue}."
            )

            ranked.append(
                {
                    "paper_id": p.get("id") or p.get("paper_id"),
                    "title": p.get("title"),
                    "score": float(total),
                    "score_components": {
                        "relevance": float(rel),
                        "citation": float(citation),
                        "recency": float(recency),
                        "venue": float(venue_score),
                        "author": float(author_score),
                        "personalization": float(pers),
                    },
                    "paper_data": p,
                    "explanation": explanation,
                }
            )

        ranked.sort(key=lambda x: x["score"], reverse=True)
        top = ranked[: min(20, len(ranked))]
        scores = [r["score"] for r in ranked] or [0.0]
        dist = {
            "0.9+": sum(1 for s in scores if s >= 0.9),
            "0.8-0.9": sum(1 for s in scores if 0.8 <= s < 0.9),
            "0.7-0.8": sum(1 for s in scores if 0.7 <= s < 0.8),
            "below_0.7": sum(1 for s in scores if s < 0.7),
        }

        return AgentResult(
            ok=True,
            data={
                "ranked_papers": ranked,
                "ranking_summary": {
                    "total_papers": len(ranked),
                    "top_score": float(max(scores)),
                    "average_score": float(sum(scores) / max(1, len(scores))),
                    "score_distribution": dist,
                },
            },
        )

