"""Chapter-level and sequence-level narrative analysis."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Callable

from ..config import compose
from ..llm import complete_json
from .chapters import Chapter, load_analysis, load_corpus, save_analysis

log = logging.getLogger("qagents.narrative")
Progress = Callable[[str], Any] | None

# All four lenses on a single chapter. McKee and Genette disagree by construction
# (see dissensus.md); affect and philosophy read the same text for what it feels
# like and what stance it takes.
CHAPTER_LENSES = ["mckee", "genette", "affect"]


async def read_chapter(
    ch: Chapter,
    *,
    context: str = "",
    language: str = "the language of the chapter",
    lenses: list[str] | None = None,
    depth: str = "deep",
) -> dict:
    """Read one chapter.

    `depth` trades wall time for deliberation. "fast" disables the model's
    reasoning pass; "deep" gives it extended reasoning and costs roughly ten times
    as much time per chapter. Batch runs default to fast, single reads to deep.
    """
    mode = {"fast": "read", "deep": "dissensus"}.get(depth, "read")
    system = compose(
        disciplines=["evidence", "economy", "dissensus"],
        lenses=lenses or CHAPTER_LENSES,
        task="chapter-read",
        language=language,
    )
    user = (
        (f"# Context from earlier chapters\n\n{context}\n\n" if context else "")
        + f"# Chapter to read: {ch.id} — {ch.title}\n\n{ch.text}"
    )
    out = await complete_json(system=system, user=user, mode=mode)
    out.setdefault("chapter", ch.id)
    out["_depth"] = depth
    out["_title"] = ch.title
    out["_words"] = ch.words
    return out


def _anchor_context(reads: list[dict], upto: int, limit: int = 12) -> str:
    """Rolling anchors from previous chapters.

    Anchors, not summaries: one sentence each keeps a long manuscript's context
    bounded while still preventing the drift that makes late-chapter analysis
    forget what the book established early.
    """
    rows = [
        f"- {r.get('chapter')} ({r.get('_title','')}): {r.get('anchor','')}"
        for r in reads[max(0, upto - limit) : upto]
        if r.get("anchor")
    ]
    return "\n".join(rows)


async def read_all_chapters(
    corpus: str,
    *,
    language: str = "the language of the chapters",
    only: list[str] | None = None,
    depth: str = "fast",
    refresh: bool = False,
    progress: Progress = None,
) -> list[dict]:
    """Read chapters in order.

    Deliberately sequential-ish: each chapter is given the anchors of the ones
    before it, which is the whole point of reading a sequence rather than a bag of
    chapters. Concurrency stays low because the anchor chain is the dependency —
    and because one 27B model serves every request anyway.
    """
    chapters = load_corpus(corpus)
    if only:
        chapters = [c for c in chapters if c.id in only or c.title in only]

    def say(m: str) -> None:
        log.info(m)
        if progress:
            progress(m)

    reads: list[dict] = []
    for i, ch in enumerate(chapters):
        cached = None if refresh else load_analysis(corpus, f"chapter-{ch.id}")
        if cached:
            say(f"{ch.id} — cached")
            reads.append(cached)
            continue
        say(f"Reading {ch.id} — {ch.title} ({ch.words}w) [{i+1}/{len(chapters)}]")
        try:
            r = await read_chapter(ch, context=_anchor_context(reads, len(reads)),
                                   language=language, depth=depth)
        except Exception as e:  # keep going; one bad chapter must not kill a run
            log.exception("chapter %s failed", ch.id)
            r = {"chapter": ch.id, "_title": ch.title, "_words": ch.words,
                 "error": f"{type(e).__name__}: {e}"}
        reads.append(r)
        save_analysis(corpus, f"chapter-{ch.id}", r)
    return reads


def _condense(reads: list[dict]) -> str:
    """Compress chapter reads for the sequence pass.

    The sequence pass needs structure, not prose: shipping every full chapter read
    would blow the window and bury the shape. Keep the load-bearing fields.
    """
    rows = []
    for r in reads:
        if r.get("error"):
            rows.append({"chapter": r.get("chapter"), "error": r["error"]})
            continue
        rows.append({
            "chapter": r.get("chapter"),
            "title": r.get("_title"),
            "anchor": r.get("anchor"),
            "events": (r.get("events") or [])[:12],
            "telling": {
                "anachronies": (r.get("telling", {}) or {}).get("anachronies", [])[:5],
                "focalization": (r.get("telling", {}) or {}).get("focalization"),
                "frequency": (r.get("telling", {}) or {}).get("frequency"),
            },
            "scenes": [
                {k: s.get(k) for k in
                 ("id", "value", "charge_before", "charge_after", "turns")}
                for s in (r.get("scenes") or [])[:8]
            ],
            "gaps": (r.get("gaps") or [])[:3],
            "triangle": r.get("triangle"),
            "affect": r.get("affect"),
            "unresolved": (r.get("unresolved") or [])[:6],
        })
    return json.dumps(rows, ensure_ascii=False, indent=1)


async def map_sequence(
    corpus: str,
    *,
    language: str = "the language of the work",
    reads: list[dict] | None = None,
    depth: str = "fast",
    progress: Progress = None,
) -> dict:
    if reads is None:
        reads = await read_all_chapters(corpus, language=language, depth=depth,
                                        progress=progress)
    if progress:
        progress(f"Mapping the sequence across {len(reads)} chapters…")
    out = await complete_json(
        system=compose(
            disciplines=["evidence", "economy", "dissensus"],
            lenses=["mckee", "genette"],
            task="sequence-map",
            language=language,
        ),
        user=f"# Per-chapter readings\n\n{_condense(reads)}",
        mode="dissensus",
    )
    save_analysis(corpus, "sequence-map", out)
    return out


def triangle_table(reads: list[dict]) -> str:
    """Render triangle drift as a text table — the shape is easier to see than read."""
    axes = ["causality", "agency", "time_linearity", "reality_consistency", "closure"]
    lines = [f"{'ch':5s} {'position':11s} " + " ".join(f"{a[:7]:>7s}" for a in axes)]
    for r in reads:
        t = r.get("triangle") or {}
        c = t.get("coordinates") or {}
        vals = " ".join(
            f"{c.get(a):7.2f}" if isinstance(c.get(a), (int, float)) else f"{'—':>7s}"
            for a in axes
        )
        lines.append(f"{str(r.get('chapter','?')):5s} {str(t.get('position','?')):11s} {vals}")
    return "\n".join(lines)
