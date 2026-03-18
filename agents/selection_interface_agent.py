from __future__ import annotations

from typing import Any, Dict, List

from agents.base_agent import AgentResult, BaseAgent


class SelectionInterfaceAgent(BaseAgent):
    def __init__(self):
        super().__init__("SELECTION_INTERFACE_AGENT")

    async def run(self, payload: Dict[str, Any]) -> AgentResult:
        ranked = payload.get("ranked_papers") or []
        user_profile = payload.get("user_profile") or {}
        session_id = payload.get("session_id")

        shown = []
        for r in ranked[:20]:
            d = r.get("paper_data") or {}
            paper_id = r.get("paper_id") or d.get("id")
            metadata = d.get("metadata") or {}
            # Best-effort source URL for the user to open
            source_url = (
                d.get("pdf_url")
                or (d.get("doi") and f"https://doi.org/{d['doi']}")
                or metadata.get("url")
                or metadata.get("arxiv_url")
            )
            display_id = d.get("arxiv_id") or d.get("doi") or paper_id
            shown.append(
                {
                    "paper_id": paper_id,
                    "display_id": display_id,
                    "title": r.get("title") or d.get("title"),
                    "year": d.get("year"),
                    "venue": d.get("venue"),
                    "authors": (d.get("authors") or [])[:8],
                    "score": r.get("score"),
                    "explanation": r.get("explanation"),
                    "abstract_preview": (d.get("abstract") or "")[:400],
                    "source": d.get("source"),
                    "arxiv_id": d.get("arxiv_id"),
                    "doi": d.get("doi"),
                    "source_url": source_url,
                    "actions": ["select", "reject", "save_for_later", "view_full"],
                }
            )

        return AgentResult(
            ok=True,
            data={
                "display_data": {
                    "papers_shown": len(shown),
                    "display_format": "ranked_list",
                    "personalization_features": ["topic_match", "author_match", "venue_match"],
                },
                "user_session": {
                    "session_id": session_id,
                    "papers_viewed": [p["paper_id"] for p in shown],
                    "papers_selected": [],
                    "papers_rejected": [],
                },
                "papers": shown,
                "next_action": "await_user_selection",
            },
        )

