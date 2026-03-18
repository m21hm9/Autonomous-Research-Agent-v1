from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List

from agents.base_agent import AgentResult, BaseAgent
from utils.deepseek_client import deepseek_chat_json, deepseek_enabled


class QueryUnderstandingAgent(BaseAgent):
    def __init__(self):
        super().__init__("QUERY_UNDERSTANDING_AGENT")

    def _extract_concepts(self, q: str) -> List[str]:
        q = q.lower()
        # naive keyword extraction: words >=4 chars, drop stopwords
        stop = {
            "with",
            "from",
            "that",
            "this",
            "what",
            "when",
            "where",
            "which",
            "paper",
            "papers",
            "study",
            "studies",
            "using",
            "based",
            "into",
            "about",
            "over",
            "under",
            "than",
            "then",
            "your",
            "their",
            "have",
            "does",
            "show",
            "find",
        }
        tokens = re.findall(r"[a-z0-9\-]{4,}", q)
        uniq = []
        for t in tokens:
            if t in stop:
                continue
            if t not in uniq:
                uniq.append(t)
        return uniq[:7]

    async def run(self, payload: Dict[str, Any]) -> AgentResult:
        user_query = (payload.get("user_query") or "").strip()
        session_context = payload.get("session_context") or {}
        user_profile = payload.get("user_profile") or {}

        # If DeepSeek is configured, use the agent prompt exactly as you authored it.
        if deepseek_enabled():
            try:
                data = await deepseek_chat_json(self.prompt, payload)
                return AgentResult(ok=True, data=data)
            except Exception:
                # fall back to deterministic logic below
                pass

        expertise = (user_profile.get("expertise_level") or "intermediate").lower()
        expertise = expertise if expertise in {"beginner", "intermediate", "expert"} else "intermediate"

        concepts = self._extract_concepts(user_query)

        interests = user_profile.get("research_interests") or {}
        interest_terms: List[str] = []
        if isinstance(interests, dict):
            for k in list(interests.keys())[:5]:
                if isinstance(k, str) and k.strip():
                    interest_terms.append(k.strip())

        base = user_query
        if interest_terms:
            base = f'({user_query}) AND ({ " OR ".join(interest_terms) })'

        # Perspectives tuned for academic search
        technical = f'({base}) AND (method OR algorithm OR model OR architecture)'
        application = f'({base}) AND (application OR benchmark OR dataset OR deployment)'
        methodology = f'({base}) AND (ablation OR evaluation OR experimental OR "state of the art")'

        now_year = datetime.utcnow().year
        year_range = [max(now_year - 4, 2000), now_year]
        if expertise == "beginner":
            temporal = "comprehensive"
            year_range = [max(now_year - 8, 1990), now_year]
        elif expertise == "expert":
            temporal = "recent"
            year_range = [max(now_year - 3, 2000), now_year]
        else:
            temporal = "recent"

        out = {
            "original_query": user_query,
            "enhanced_queries": [
                {"perspective": "technical", "query": technical, "weight": 0.4, "reasoning": "Targets methods/models."},
                {"perspective": "application", "query": application, "weight": 0.3, "reasoning": "Finds applied/benchmark work."},
                {"perspective": "methodology", "query": methodology, "weight": 0.3, "reasoning": "Finds evaluation & experimental detail."},
            ],
            "extracted_concepts": concepts,
            "temporal_context": temporal,
            "user_expertise_adaptation": expertise,
            "search_parameters": {
                "year_range": year_range,
                "min_citations": 0 if expertise != "expert" else 5,
                "venues": ["arxiv", "acl", "neurips", "icml", "iclr"],
            },
        }
        return AgentResult(ok=True, data=out)

