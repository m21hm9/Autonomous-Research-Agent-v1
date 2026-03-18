from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

from config.settings import settings


@dataclass
class TavilyResult:
    title: str
    url: str
    content: str | None


def tavily_enabled() -> bool:
    return bool(settings.tavily_api_key)


def tavily_search(query: str, max_results: int = 10) -> List[TavilyResult]:
    """
    Uses Tavily to find relevant web pages (papers, blog posts, publisher pages).
    """
    if not settings.tavily_api_key:
        return []
    from tavily import TavilyClient

    client = TavilyClient(api_key=settings.tavily_api_key)
    res: Dict[str, Any] = client.search(query=query, max_results=max_results, include_raw_content=False)
    out: List[TavilyResult] = []
    for r in res.get("results", []) or []:
        out.append(
            TavilyResult(
                title=(r.get("title") or "").strip(),
                url=(r.get("url") or "").strip(),
                content=(r.get("content") or "").strip() if r.get("content") else None,
            )
        )
    return out

