"""SearXNG client with engine tiers tuned for research quality."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Iterable

import httpx

from ..config import settings

# Engine tiers. Availability depends on the connected SearXNG instance.
TIERS: dict[str, list[str]] = {
    "web": ["duckduckgo web", "bing", "yandex", "privacywall", "zapmeta", "reloado"],
    # Small-web indexes. Slower and sparser, but they surface first-person essays
    # and obscure criticism that the majors bury under SEO.
    "deep_web": ["marginalia", "mwmbl", "searchmysite", "wiby"],
    "academic": ["crossref", "openalex", "pubmed", "arxiv", "google scholar",
                 "openairepublications"],
    "texts": ["wikisource", "openlibrary", "wikiquote", "wikibooks", "wikiversity"],
    "news": ["google news", "qwant news", "reuters"],
    "code": ["github", "hackernews", "lobste.rs"],
}


def normalize_tiers(tiers: Iterable[str]) -> list[str]:
    """Keep only real tiers, always leaving at least one.

    The planner is a language model and will occasionally invent a plausible tier
    name ("critical", "philosophy"). Passing that through yields an empty engine
    list and a silently sourceless round, so unknown names fall back to `web`.
    """
    known = [t for t in dict.fromkeys(tiers) if t in TIERS]
    return known or ["web"]


@dataclass
class Hit:
    title: str
    url: str
    snippet: str = ""
    engine: str = ""
    score: float = 0.0
    published: str | None = None
    tier: str = ""

    def key(self) -> str:
        u = self.url.split("#")[0].rstrip("/")
        for p in ("https://", "http://", "www."):
            if u.startswith(p):
                u = u[len(p):]
        return u.lower()


@dataclass
class SearchResult:
    query: str
    hits: list[Hit] = field(default_factory=list)
    unresponsive: list = field(default_factory=list)


async def search(
    query: str,
    *,
    tiers: Iterable[str] = ("web",),
    limit: int = 10,
    language: str = "all",
    time_range: str | None = None,
) -> SearchResult:
    tiers = normalize_tiers(tiers)
    engines = [e for t in tiers for e in TIERS[t]]
    tier_of = {e: t for t in tiers for e in TIERS[t]}
    params = {
        "q": query,
        "format": "json",
        "language": language,
        "engines": ",".join(engines),
    }
    if time_range:
        params["time_range"] = time_range
    async with httpx.AsyncClient(timeout=45.0) as c:
        r = await c.get(f"{settings().searx_url}/search", params=params)
        r.raise_for_status()
        data = r.json()
    hits = [
        Hit(
            title=(h.get("title") or "").strip(),
            url=h.get("url") or "",
            snippet=(h.get("content") or "").strip(),
            engine=h.get("engine") or "",
            score=float(h.get("score") or 0),
            published=h.get("publishedDate"),
            tier=tier_of.get(h.get("engine") or "", ""),
        )
        for h in data.get("results", [])
        if h.get("url")
    ]
    return SearchResult(query, hits[:limit], data.get("unresponsive_engines") or [])


async def multi_search(
    queries: list[str],
    *,
    tiers: Iterable[str] = ("web",),
    per_query: int = 8,
    language: str = "all",
) -> list[Hit]:
    """Fan out several queries, then merge.

    Merge rule: a URL found by several *independent queries* is upweighted, because
    convergence from different phrasings is a much better relevance signal than any
    single engine's own score.
    """
    results = await asyncio.gather(
        *(search(q, tiers=tiers, limit=per_query, language=language) for q in queries),
        return_exceptions=True,
    )
    merged: dict[str, Hit] = {}
    seen_by: dict[str, set[str]] = {}
    for res in results:
        if isinstance(res, BaseException):
            continue
        for h in res.hits:
            k = h.key()
            seen_by.setdefault(k, set()).add(res.query)
            if k not in merged or len(h.snippet) > len(merged[k].snippet):
                merged[k] = h
    for k, h in merged.items():
        h.score += 2.0 * (len(seen_by[k]) - 1)
    return sorted(merged.values(), key=lambda h: -h.score)
