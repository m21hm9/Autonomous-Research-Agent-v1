from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

import feedparser
import requests


@dataclass
class ArxivPaper:
    arxiv_id: str
    title: str
    authors: List[str]
    abstract: str
    year: int | None
    pdf_url: str | None
    categories: List[str]
    metadata: Dict[str, Any]


def search_arxiv(query: str, max_results: int = 50) -> List[ArxivPaper]:
    formatted_query = query.replace(" ", "+")
    url = (
        "http://export.arxiv.org/api/query?"
        f"search_query=all:{formatted_query}&start=0&max_results={max_results}"
    )
    try:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        feed = feedparser.parse(resp.text)
    except requests.RequestException:
        # 4xx/5xx (including 429 rate limit) – treat as "no results" so the system keeps working.
        return []

    out: List[ArxivPaper] = []
    for entry in feed.entries:
        # id like "http://arxiv.org/abs/2301.00001v2"
        raw_id = getattr(entry, "id", "")
        arxiv_id = raw_id.split("/abs/")[-1].split("v")[0] if raw_id else ""

        title = " ".join((entry.title or "").split())
        abstract = " ".join((getattr(entry, "summary", "") or "").split())
        authors = [a.name for a in getattr(entry, "authors", []) if getattr(a, "name", None)]

        pdf_url = None
        for link in getattr(entry, "links", []) or []:
            if getattr(link, "type", "") == "application/pdf":
                pdf_url = getattr(link, "href", None)
                break
        if not pdf_url and arxiv_id:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}"

        cats = []
        for t in getattr(entry, "tags", []) or []:
            term = getattr(t, "term", None)
            if term:
                cats.append(term)

        year = None
        published = getattr(entry, "published", None)
        if published and len(published) >= 4:
            try:
                year = int(published[:4])
            except ValueError:
                year = None

        out.append(
            ArxivPaper(
                arxiv_id=arxiv_id,
                title=title,
                authors=authors,
                abstract=abstract,
                year=year,
                pdf_url=pdf_url,
                categories=cats,
                metadata={
                    "categories": cats,
                    "updated": getattr(entry, "updated", None),
                    "published": published,
                    "arxiv_url": raw_id,
                },
            )
        )
    return out

