"""Fetch and extract readable text from URLs."""
from __future__ import annotations

import asyncio
import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path

import httpx
import trafilatura

from ..config import VAR

log = logging.getLogger("qagents.fetch")
CACHE = VAR / "cache" / "pages"
CACHE.mkdir(parents=True, exist_ok=True)

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

SKIP_SUFFIXES = (".pdf", ".zip", ".mp4", ".mp3", ".jpg", ".png", ".gif", ".epub")


@dataclass
class Page:
    url: str
    title: str
    text: str
    ok: bool = True
    error: str = ""

    @property
    def words(self) -> int:
        return len(self.text.split())


# Consent walls, CAPTCHA pages and "enable JavaScript" interstitials extract
# cleanly and can clear a word floor, then poison the corpus with a page that
# says nothing. Cheap to detect, expensive to miss.
_JUNK_TITLES = ("javascript required", "just a moment", "access denied",
                "are you a robot", "attention required", "please enable",
                "captcha", "403 forbidden", "404", "page not found",
                "before you continue", "security check")


def _is_interstitial(title: str, text: str) -> bool:
    t = (title or "").lower().strip()
    if any(j in t for j in _JUNK_TITLES):
        return True
    head = " ".join(text.split()[:60]).lower()
    return ("enable javascript" in head and len(text.split()) < 400) or (
        "verifying you are human" in head)


def _cache_path(url: str) -> Path:
    return CACHE / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".txt")


async def fetch_page(url: str, *, timeout: float = 20.0, use_cache: bool = True) -> Page:
    if url.lower().split("?")[0].endswith(SKIP_SUFFIXES):
        return Page(url, "", "", ok=False, error="unsupported content type")
    cp = _cache_path(url)
    if use_cache and cp.exists():
        blob = cp.read_text(encoding="utf-8")
        title, _, text = blob.partition("\n\n")
        return Page(url, title, text)
    try:
        async with httpx.AsyncClient(
            timeout=timeout, follow_redirects=True,
            headers={"User-Agent": UA, "Accept-Language": "en,es;q=0.8"},
        ) as c:
            r = await c.get(url)
            r.raise_for_status()
            ctype = r.headers.get("content-type", "")
            if "html" not in ctype and "text" not in ctype:
                return Page(url, "", "", ok=False, error=f"content-type {ctype}")
            html = r.text
    except Exception as e:
        return Page(url, "", "", ok=False, error=f"{type(e).__name__}: {str(e)[:90]}")

    text = trafilatura.extract(
        html, include_comments=False, include_tables=True,
        no_fallback=False, favor_recall=True,
    ) or ""
    meta = trafilatura.extract_metadata(html)
    title = (getattr(meta, "title", None) or "").strip()
    if len(text.split()) < 120:
        return Page(url, title, text, ok=False, error="too little extractable text")
    if _is_interstitial(title, text):
        return Page(url, title, text, ok=False, error="bot wall / JS interstitial")
    cp.write_text(f"{title}\n\n{text}", encoding="utf-8")
    return Page(url, title, text)


async def fetch_many(urls: list[str], *, concurrency: int = 8, timeout: float = 20.0) -> list[Page]:
    sem = asyncio.Semaphore(concurrency)

    async def one(u: str) -> Page:
        async with sem:
            return await fetch_page(u, timeout=timeout)

    return list(await asyncio.gather(*(one(u) for u in urls)))


def clip(text: str, max_words: int) -> str:
    """Trim to a word budget, keeping the head.

    Head-keeping is deliberate: articles front-load their thesis, and a middle-out
    sample reads as incoherent to the model in a way a truncated head does not.
    """
    w = text.split()
    return text if len(w) <= max_words else " ".join(w[:max_words]) + " […]"
