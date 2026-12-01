"""Deep research: plan → search → read → gap-check → iterate → synthesize."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable

from ..config import compose
from ..llm import complete, complete_json
from .fetch import Page, clip, fetch_many
from .searx import Hit, multi_search

log = logging.getLogger("qagents.research")

Progress = Callable[[str], Any] | None


@dataclass
class Source:
    n: int
    title: str
    url: str
    words: int
    tier: str = ""

    def cite(self) -> str:
        return f"[{self.n}] {self.title} — {self.url}"


@dataclass
class ResearchResult:
    question: str
    report: str
    sources: list[Source] = field(default_factory=list)
    plan: dict = field(default_factory=dict)
    rounds: int = 0
    notes: dict = field(default_factory=dict)

    def markdown(self) -> str:
        out = [self.report.strip(), "", "## Sources", ""]
        out += [s.cite() for s in self.sources]
        if self.notes.get("contradictions"):
            out += ["", "## Contradictions found", ""]
            out += [f"- {c.get('claim','')}" for c in self.notes["contradictions"]]
        return "\n".join(out)


def _pack(pages: list[Page], sources: list[Source], budget_words: int) -> str:
    """Render fetched pages into a numbered corpus within a word budget.

    Budget is split evenly rather than first-come: letting one 20k-word page eat
    the whole context is how a five-source answer silently becomes a one-source one.
    """
    if not pages:
        return "(no sources could be read)"
    per = max(400, budget_words // max(1, len(pages)))
    blocks = []
    for src, pg in zip(sources, pages):
        blocks.append(f"### [{src.n}] {src.title}\nURL: {src.url}\n\n{clip(pg.text, per)}")
    return "\n\n".join(blocks)


async def deep_research(
    question: str,
    *,
    max_rounds: int = 2,
    max_sources: int = 10,
    language: str = "the language of the question",
    depth_words: int = 60_000,
    progress: Progress = None,
) -> ResearchResult:
    def say(m: str) -> None:
        log.info(m)
        if progress:
            progress(m)

    # ── 1. Plan ──────────────────────────────────────────────────────────────
    say("Planning searches…")
    plan = await complete_json(
        system=compose(disciplines=["evidence", "economy"], task="research-plan"),
        user=f"Question:\n{question}",
        mode="forensic",
    )
    queries = plan.get("queries") or [{"q": question, "tiers": ["web"]}]

    all_hits: dict[str, Hit] = {}
    sources: list[Source] = []
    pages: list[Page] = []
    notes: dict[str, Any] = {}
    rounds = 0

    while rounds < max_rounds:
        rounds += 1
        qs = [q.get("q", "") for q in queries if q.get("q")]
        tiers = sorted({t for q in queries for t in (q.get("tiers") or ["web"])})
        say(f"Round {rounds}: {len(qs)} queries across {', '.join(tiers)}…")

        hits = await multi_search(qs, tiers=tuple(tiers), per_query=8)
        fresh = [h for h in hits if h.key() not in all_hits]
        for h in fresh:
            all_hits[h.key()] = h
        want = fresh[: max(3, max_sources - len(sources))]
        if not want:
            break

        say(f"Reading {len(want)} sources…")
        got = await fetch_many([h.url for h in want])
        for h, pg in zip(want, got):
            if not pg.ok or len(sources) >= max_sources:
                continue
            sources.append(Source(len(sources) + 1, pg.title or h.title, h.url,
                                  pg.words, h.tier))
            pages.append(pg)

        if not pages:
            say("No source could be read; retrying with different queries.")
            if rounds >= max_rounds:
                break
            continue

        # ── 2. Gap check ─────────────────────────────────────────────────────
        if rounds >= max_rounds or len(sources) >= max_sources:
            break
        say("Checking what is still missing…")
        gap = await complete_json(
            system=compose(disciplines=["evidence", "economy"], task="research-gap"),
            user=(f"Question:\n{question}\n\n# Sources read so far\n\n"
                  f"{_pack(pages, sources, 24_000)}"),
            mode="analytic",
        )
        notes.update({k: gap.get(k) for k in
                      ("contradictions", "single_source_claims", "missing")
                      if gap.get(k)})
        if not gap.get("should_continue") or not gap.get("follow_up"):
            say("Evidence is sufficient.")
            break
        queries = gap["follow_up"][:3]

    # ── 3. Synthesize ────────────────────────────────────────────────────────
    say(f"Writing report from {len(sources)} sources…")
    ctx = _pack(pages, sources, depth_words)
    extra = ""
    if notes.get("contradictions"):
        extra = ("The gap check flagged these contradictions between sources; "
                 "address them explicitly in the body:\n"
                 + "\n".join(f"- {c.get('claim','')}" for c in notes["contradictions"]))
    report = await complete(
        system=compose(
            disciplines=["evidence", "economy", "anti-cliche"],
            task="research-report",
            extra=extra or None,
            language=language,
        ),
        user=f"# Question\n\n{question}\n\n# Numbered sources\n\n{ctx}",
        mode="synthesis",
    )
    return ResearchResult(question, report.strip(), sources, plan, rounds, notes)


async def quick_search(
    query: str, *, tiers: tuple[str, ...] = ("web",), limit: int = 8
) -> list[Hit]:
    return (await multi_search([query], tiers=tiers, per_query=limit))[:limit]
