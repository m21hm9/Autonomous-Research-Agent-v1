from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import requests


@dataclass
class S2Paper:
    paper_id: str
    title: str
    authors: List[str]
    abstract: str | None
    year: int | None
    venue: str | None
    citation_count: int
    external_ids: Dict[str, Any]


def search_semantic_scholar(query: str, api_key: str | None = None, limit: int = 50) -> List[S2Paper]:
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "limit": limit,
        "fields": "title,authors,year,abstract,citationCount,venue,externalIds",
    }
    headers = {}
    if api_key:
        headers["x-api-key"] = api_key
    resp = requests.get(url, params=params, headers=headers, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    out: List[S2Paper] = []
    for item in data.get("data", []) or []:
        authors = [a.get("name") for a in item.get("authors", []) if a.get("name")]
        out.append(
            S2Paper(
                paper_id=item.get("paperId", ""),
                title=item.get("title") or "",
                authors=authors,
                abstract=item.get("abstract"),
                year=item.get("year"),
                venue=item.get("venue"),
                citation_count=int(item.get("citationCount") or 0),
                external_ids=item.get("externalIds") or {},
            )
        )
    return out


def get_citation_count(paper_id: str, api_key: str | None = None) -> Optional[int]:
    if not paper_id:
        return None
    url = f"https://api.semanticscholar.org/graph/v1/paper/{paper_id}"
    params = {"fields": "citationCount"}
    headers = {}
    if api_key:
        headers["x-api-key"] = api_key
    resp = requests.get(url, params=params, headers=headers, timeout=30)
    resp.raise_for_status()
    return int(resp.json().get("citationCount") or 0)

