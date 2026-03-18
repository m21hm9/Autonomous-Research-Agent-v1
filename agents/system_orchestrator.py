from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from agents.memory_coordinator import MemoryCoordinator
from agents.multi_source_search_agent import MultiSourceSearchAgent
from agents.paper_ranking_agent import PaperRankingAgent
from agents.query_understanding_agent import QueryUnderstandingAgent
from agents.reflection_agent import ReflectionAgent
from agents.selection_interface_agent import SelectionInterfaceAgent
from agents.stanford_phd_agent import StanfordPhDAgent
from agents.citation_network_analyst import CitationNetworkAnalyst
from agents.correlation_engine_agent import CorrelationEngineAgent
from agents.insight_synthesis_agent import InsightSynthesisAgent
from agents.feedback_learning_agent import FeedbackLearningAgent
from database.supabase_client import get_supabase
from utils.embeddings import embed_text


class SystemOrchestrator:
    def __init__(self):
        self.memory = MemoryCoordinator()
        self.query_agent = QueryUnderstandingAgent()
        self.search_agent = MultiSourceSearchAgent()
        self.rank_agent = PaperRankingAgent()
        self.reflect_agent = ReflectionAgent()
        self.select_agent = SelectionInterfaceAgent()
        self.phd_agent = StanfordPhDAgent()
        self.citation_agent = CitationNetworkAnalyst()
        self.correlation_agent = CorrelationEngineAgent()
        self.synthesis_agent = InsightSynthesisAgent()
        self.feedback_agent = FeedbackLearningAgent()

    async def ensure_user(self, email: str | None = None) -> Dict[str, Any]:
        sb = get_supabase()
        if email:
            existing = sb.table("users").select("*").eq("email", email).maybe_single().execute().data
            if existing:
                # Ensure preferences row exists
                sb.table("user_preferences").upsert({"user_id": existing["id"]}).execute()
                return existing
        user = sb.table("users").insert({"email": email}).execute().data[0]
        sb.table("user_preferences").insert({"user_id": user["id"]}).execute()
        return user

    async def create_session(self, user_id: str, current_query: str | None = None) -> Dict[str, Any]:
        sb = get_supabase()
        session = sb.table("sessions").insert({"user_id": user_id, "current_query": current_query}).execute().data[0]
        return session

    async def phase1_search_and_discovery(
        self, user_query: str, user: Dict[str, Any], session: Dict[str, Any]
    ) -> Dict[str, Any]:
        # Load memory layers
        memory = await self.memory.get_long_term_memory(str(user["id"]))
        interaction_history = await self.memory.get_interaction_memory(str(user["id"]), limit=100)

        q_out = await self.query_agent.run(
            {
                "user_query": user_query,
                "session_context": session,
                "user_profile": memory.get("user") or {},
                "interaction_history": interaction_history,
            }
        )
        enhanced = q_out.data["enhanced_queries"]
        params = q_out.data["search_parameters"]

        search_out = await self.search_agent.run({"enhanced_queries": enhanced, "search_parameters": params})
        papers = search_out.data["papers"]

        query_emb = await embed_text(user_query)
        rank_out = await self.rank_agent.run(
            {
                "papers": papers,
                "user_profile": memory.get("user") or {},
                "preferences": memory.get("preferences") or {},
                "query_embedding": query_emb,
                "interaction_history": interaction_history,
            }
        )

        refl_out = await self.reflect_agent.run(
            {
                "ranked_papers": rank_out.data["ranked_papers"],
                "enhanced_queries": enhanced,
                "search_parameters": params,
                "interaction_history": interaction_history,
                "session_context": session,
            }
        )

        # Update session
        await self.memory.upsert_session(
            {"id": session["id"], "current_query": user_query, "search_history": [q_out.data]}
        )

        display_out = await self.select_agent.run(
            {
                "ranked_papers": rank_out.data["ranked_papers"],
                "user_profile": memory.get("user") or {},
                "session_id": session["id"],
            }
        )

        return {
            "query_understanding": q_out.data,
            "search": search_out.data,
            "ranking": rank_out.data,
            "reflection": refl_out.data,
            "selection_ui": display_out.data,
        }

    async def analyze_selected(self, user_id: str, session_id: str, paper_ids: List[str]) -> Dict[str, Any]:
        sb = get_supabase()
        # Allow both internal UUIDs and external identifiers (doi / arxiv_id).
        from uuid import UUID
        import re

        def is_uuid(val: str) -> bool:
            try:
                UUID(str(val))
                return True
            except Exception:
                return False

        normalized = [str(p).strip() for p in paper_ids if str(p).strip()]
        id_keys = [p for p in normalized if is_uuid(p)]
        other_keys = [p for p in normalized if not is_uuid(p)]

        # Also support URLs (arXiv / DOI / direct PDF URLs)
        url_keys: list[str] = []
        extra_ids: list[str] = []
        for key in other_keys:
            if key.startswith("http://") or key.startswith("https://"):
                url_keys.append(key)
                # arXiv url → extract id
                m = re.search(r"arxiv\.org/(abs|pdf)/([0-9.]+)", key)
                if m:
                    extra_ids.append(m.group(2))
                # doi.org url → extract doi
                m2 = re.search(r"doi\.org/(.+)$", key)
                if m2:
                    extra_ids.append(m2.group(1))

        if extra_ids:
            other_keys = other_keys + extra_ids

        papers: List[Dict[str, Any]] = []
        if id_keys:
            res = sb.table("papers").select("*").in_("id", id_keys).execute()
            papers.extend(res.data or [])

        if other_keys:
            # Try matching by doi and arxiv_id as well.
            doi_res = sb.table("papers").select("*").in_("doi", other_keys).execute()
            arxiv_res = sb.table("papers").select("*").in_("arxiv_id", other_keys).execute()
            seen: set[str] = {str(p["id"]) for p in papers if p.get("id")}
            for row in (doi_res.data or []):
                if str(row["id"]) not in seen:
                    papers.append(row)
                    seen.add(str(row["id"]))
            for row in (arxiv_res.data or []):
                if str(row["id"]) not in seen:
                    papers.append(row)
                    seen.add(str(row["id"]))

        if url_keys:
            pdf_res = sb.table("papers").select("*").in_("pdf_url", url_keys).execute()
            seen = {str(p["id"]) for p in papers if p.get("id")}
            for row in (pdf_res.data or []):
                if str(row["id"]) not in seen:
                    papers.append(row)
                    seen.add(str(row["id"]))

        # If nothing matched, return empty result set.
        if not papers:
            return {"results": [], "warning": "No matching papers found for provided IDs/DOIs/arxiv_ids/URLs."}

        analyses_out = await self.phd_agent.run(
            {"selected_papers": papers, "session_context": {"session_id": session_id}, "related_papers": [], "past_analyses": []}
        )

        # Store interactions for actually resolved paper IDs
        for p in papers:
            pid = p.get("id")
            if not pid:
                continue
            await self.memory.insert_interaction(
                {
                    "user_id": user_id,
                    "paper_id": pid,
                    "interaction_type": "selected",
                    "session_id": session_id,
                }
            )

        # (Optional) citation + correlation + synthesis stubs
        per_paper = []
        for a in analyses_out.data.get("analyses", []):
            citation = await self.citation_agent.run({"paper_analysis": a, "paper_id": a.get("paper_id"), "citation_data": []})
            corr = await self.correlation_agent.run({"paper_analysis": a, "citation_analysis": citation.data, "historical_patterns": []})
            synth = await self.synthesis_agent.run(
                {
                    "paper_analysis": a,
                    "citation_analysis": citation.data,
                    "correlation_analysis": corr.data,
                    "user_profile": (sb.table("users").select("*").eq("id", user_id).single().execute().data or {}),
                    "past_feedback": [],
                    "session_context": {"session_id": session_id},
                }
            )
            per_paper.append({"analysis": a, "citation": citation.data, "correlation": corr.data, "synthesis": synth.data})

        return {"results": per_paper}

