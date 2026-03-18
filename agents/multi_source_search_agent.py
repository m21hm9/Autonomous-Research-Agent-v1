from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Tuple

from agents.base_agent import AgentResult, BaseAgent
from config.settings import settings
from database.supabase_client import get_supabase
from utils.arxiv_client import search_arxiv
from utils.crossref_client import search_crossref
from utils.embeddings import embed_text
from utils.openalex_client import search_openalex
from utils.tavily_client import tavily_enabled, tavily_search


def _norm_title(t: str) -> str:
    return " ".join((t or "").lower().split())


class MultiSourceSearchAgent(BaseAgent):
    def __init__(self):
        super().__init__("MULTI_SOURCE_SEARCH_AGENT")

    async def _search_one(self, perspective_query: str) -> Dict[str, List[Dict[str, Any]]]:
        # Run blocking clients in threads to keep FastAPI responsive.
        arxiv_task = asyncio.to_thread(search_arxiv, perspective_query, 50)
        openalex_task = asyncio.to_thread(search_openalex, perspective_query, 50)
        cr_task = asyncio.to_thread(search_crossref, perspective_query, 50)
        tav_task = asyncio.to_thread(tavily_search, perspective_query, 10) if tavily_enabled() else None
        if tav_task:
            arxiv_res, openalex_res, cr_res, tav_res = await asyncio.gather(arxiv_task, openalex_task, cr_task, tav_task)
        else:
            arxiv_res, openalex_res, cr_res = await asyncio.gather(arxiv_task, openalex_task, cr_task)
            tav_res = []

        arxiv = [
            {
                "arxiv_id": p.arxiv_id,
                "doi": None,
                "title": p.title,
                "authors": p.authors,
                "abstract": p.abstract,
                "venue": "arXiv",
                "year": p.year,
                "citation_count": 0,
                "pdf_url": p.pdf_url,
                "source": "arxiv",
                "metadata": p.metadata,
            }
            for p in arxiv_res
            if p.title
        ]
        openalex = [
            {
                "arxiv_id": None,
                "doi": p.doi,
                "title": p.title,
                "authors": p.authors,
                "abstract": p.abstract,
                "venue": p.venue,
                "year": p.year,
                "citation_count": int(p.citation_count or 0),
                "pdf_url": None,
                "source": "openalex",
                "metadata": {"work_id": p.work_id, "primary_location_source": p.primary_location_source},
            }
            for p in openalex_res
            if p.title
        ]
        cr = [
            {
                "arxiv_id": None,
                "doi": p.doi,
                "title": p.title,
                "authors": p.authors,
                "abstract": p.abstract,
                "venue": p.venue,
                "year": p.year,
                "citation_count": 0,
                "pdf_url": None,
                "source": "crossref",
                "metadata": p.metadata,
            }
            for p in cr_res
            if p.title
        ]

        tav = []
        # Map Tavily web hits into "paper-like" records.
        for r in tav_res or []:
            if not r.title:
                continue
            tav.append(
                {
                    "arxiv_id": None,
                    "doi": None,
                    "title": r.title,
                    "authors": [],
                    "abstract": r.content,
                    "venue": "Web",
                    "year": None,
                    "citation_count": 0,
                    "pdf_url": r.url,
                    "source": "tavily",
                    "metadata": {"url": r.url},
                }
            )

        return {"arxiv": arxiv, "openalex": openalex, "crossref": cr, "tavily": tav}

    def _dedupe(self, paper_dicts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        by_key: Dict[str, Dict[str, Any]] = {}
        for p in paper_dicts:
            key = None
            if p.get("doi"):
                key = f"doi:{(p['doi'] or '').lower()}"
            elif p.get("arxiv_id"):
                key = f"arxiv:{(p['arxiv_id'] or '').lower()}"
            else:
                key = f"title:{_norm_title(p.get('title') or '')}"
            if key in by_key:
                # keep the "richer" one: prefer one with abstract and citations
                cur = by_key[key]
                if (not cur.get("abstract") and p.get("abstract")) or (p.get("citation_count", 0) > cur.get("citation_count", 0)):
                    by_key[key] = p
            else:
                by_key[key] = p
        return list(by_key.values())

    async def _upsert_papers(self, papers: List[Dict[str, Any]]) -> Tuple[int, int]:
        sb = get_supabase()
        new_added = 0
        total = 0
        for p in papers:
            total += 1
            arxiv_id = p.get("arxiv_id")
            doi = p.get("doi")
            # Existence check
            existing: Dict[str, Any] | None = None
            if arxiv_id:
                res = sb.table("papers").select("id").eq("arxiv_id", arxiv_id).limit(1).execute()
                rows = (res.data or []) if hasattr(res, "data") else []
                existing = rows[0] if rows else None
            if not existing and doi:
                res = sb.table("papers").select("id").eq("doi", doi).limit(1).execute()
                rows = (res.data or []) if hasattr(res, "data") else []
                existing = rows[0] if rows else None

            if not existing:
                emb = None
                if p.get("abstract"):
                    emb = await embed_text(p["abstract"])
                row = {
                    "arxiv_id": arxiv_id,
                    "doi": doi,
                    "title": p.get("title"),
                    "authors": p.get("authors") or [],
                    "abstract": p.get("abstract"),
                    "venue": p.get("venue"),
                    "year": p.get("year"),
                    "citation_count": int(p.get("citation_count") or 0),
                    "pdf_url": p.get("pdf_url"),
                    "metadata": p.get("metadata") or {},
                    "embedding": emb,
                }
                try:
                    sb.table("papers").insert(row).execute()
                    new_added += 1
                except Exception:
                    # If Supabase is temporarily unavailable (e.g. 502 via Cloudflare),
                    # skip insertion but keep search results in memory.
                    pass
            else:
                # update citation_count if higher, fill missing abstract/venue/year
                pid = existing.get("id")
                updates = {}
                if p.get("citation_count") is not None:
                    updates["citation_count"] = int(p.get("citation_count") or 0)
                for f in ["abstract", "venue", "year", "pdf_url"]:
                    if p.get(f):
                        updates[f] = p.get(f)
                if updates:
                    sb.table("papers").update(updates).eq("id", pid).execute()
        return total, new_added

    async def run(self, payload: Dict[str, Any]) -> AgentResult:
        enhanced = payload.get("enhanced_queries") or []
        if not enhanced:
            return AgentResult(ok=True, data={"papers": [], "search_summary": {"total_found": 0, "unique_papers": 0}})

        all_papers: List[Dict[str, Any]] = []
        per_source = {"arxiv": 0, "openalex": 0, "crossref": 0, "tavily": 0}

        for q in enhanced:
            query = (q.get("query") or "").strip()
            if not query:
                continue
            res = await self._search_one(query)
            for k in per_source:
                per_source[k] += len(res.get(k, []))
            all_papers.extend(res.get("arxiv", []))
            all_papers.extend(res.get("openalex", []))
            all_papers.extend(res.get("crossref", []))
            all_papers.extend(res.get("tavily", []))

        unique = self._dedupe(all_papers)
        total, new_added = await self._upsert_papers(unique)

        return AgentResult(
            ok=True,
            data={
                "papers": unique,
                "search_summary": {
                    "total_found": int(sum(per_source.values())),
                    "unique_papers": len(unique),
                    "new_papers_added": new_added,
                    "sources": per_source,
                },
            },
        )

