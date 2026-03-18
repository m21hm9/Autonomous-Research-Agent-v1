from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import requests


@dataclass
class CrossrefWork:
    doi: str
    title: str
    authors: List[str]
    year: int | None
    venue: str | None
    abstract: str | None
    metadata: Dict[str, Any]


def search_crossref(query: str, rows: int = 50) -> List[CrossrefWork]:
    url = "https://api.crossref.org/works"
    params = {"query": query, "rows": rows}
    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()
    items = resp.json().get("message", {}).get("items", []) or []

    out: List[CrossrefWork] = []
    for it in items:
        doi = (it.get("DOI") or "").strip()
        title = " ".join(((it.get("title") or [""])[0] or "").split())
        authors = []
        for a in it.get("author", []) or []:
            given = (a.get("given") or "").strip()
            family = (a.get("family") or "").strip()
            name = (f"{given} {family}").strip()
            if name:
                authors.append(name)
        year = None
        issued = (it.get("issued") or {}).get("date-parts") or []
        if issued and issued[0]:
            try:
                year = int(issued[0][0])
            except Exception:
                year = None
        venue = (it.get("container-title") or [""])[0] or None
        abstract = it.get("abstract")
        out.append(
            CrossrefWork(
                doi=doi,
                title=title,
                authors=authors,
                year=year,
                venue=venue,
                abstract=abstract,
                metadata={"type": it.get("type"), "publisher": it.get("publisher")},
            )
        )
    return out

