from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import requests


@dataclass
class OpenAlexWork:
    work_id: str
    title: str
    authors: List[str]
    abstract: Optional[str]
    year: Optional[int]
    venue: Optional[str]
    citation_count: int
    doi: Optional[str]
    primary_location_source: Optional[str]


def search_openalex(query: str, per_page: int = 50) -> List[OpenAlexWork]:
    """
    Simple OpenAlex search wrapper.
    Docs: https://docs.openalex.org/api-entities/works/search-works
    """
    url = "https://api.openalex.org/works"
    params = {
        "search": query,
        "per-page": per_page,
    }
    try:
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException:
        # If OpenAlex is temporarily down or rate-limiting, just return no results
        return []
    results = data.get("results", []) or []

    out: List[OpenAlexWork] = []
    for w in results:
        title = (w.get("title") or "").strip()
        if not title:
            continue

        # authorships -> display_name
        authors = []
        for a in w.get("authorships", []) or []:
            name = (a.get("author", {}) or {}).get("display_name")
            if name:
                authors.append(name)

        # abstract is in inverted-index format sometimes
        abstract = None
        ai = w.get("abstract_inverted_index")
        if isinstance(ai, dict) and ai:
            # reconstruct abstract from inverted index
            # ai: {"word": [pos1, pos2, ...]}
            max_pos = max(pos for positions in ai.values() for pos in positions)
            words = [""] * (max_pos + 1)
            for word, positions in ai.items():
                for pos in positions:
                    if 0 <= pos < len(words):
                        words[pos] = word
            abstract = " ".join(words).strip()

        # publication year
        year = w.get("publication_year")
        venue = None
        venue_info = (w.get("primary_location") or {}).get("source") or {}
        if isinstance(venue_info, dict):
            venue = venue_info.get("display_name")

        doi = None
        ids = w.get("ids") or {}
        if isinstance(ids, dict):
            doi = ids.get("doi")
            if isinstance(doi, str) and doi.lower().startswith("https://doi.org/"):
                doi = doi.split("https://doi.org/")[-1]

        cit = int(w.get("cited_by_count") or 0)
        work_id = w.get("id") or ""

        out.append(
            OpenAlexWork(
                work_id=work_id,
                title=title,
                authors=authors,
                abstract=abstract,
                year=year,
                venue=venue,
                citation_count=cit,
                doi=doi,
                primary_location_source=venue,
            )
        )
    return out

