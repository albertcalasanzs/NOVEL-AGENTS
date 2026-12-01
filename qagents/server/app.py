"""OpenAPI tool server for Open WebUI.

Every endpoint here becomes a tool the model can call, and Open WebUI lets the user
toggle the whole server on and off per conversation. Operation summaries and
descriptions ARE the model's instructions for when to call each one, so they are
written for that audience, not as documentation.
"""
from __future__ import annotations

import logging
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ..affect.read import guide as guide_fn
from ..affect.read import read_affect
from ..config import settings
from ..llm import LLMError
from ..llm import health as llm_health
from ..narrative.analyze import map_sequence, read_all_chapters, read_chapter, triangle_table
from ..narrative.chapters import (Chapter, list_corpora, load_analysis, load_chapters,
                                  load_corpus, save_corpus)
from ..narrative.locate import Ambiguous, find as find_files, resolve as resolve_file
from ..poetics.write import read_verse, write_verse
from ..research.pipeline import deep_research, quick_search
from ..research.searx import TIERS

log = logging.getLogger("qagents.server")

app = FastAPI(
    title="Novel Agents",
    version="0.1.0",
    description=(
        "Narrative, affective and research tools running against a local model. "
        "Analysis is evidence-tagged and multi-lens; it never returns an overall "
        "quality score."
    ),
    servers=[{"url": f"http://{settings().host}:{settings().port}"}],
)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

Tier = Literal["web", "deep_web", "academic", "texts", "news", "code"]


def _fail(e: Exception) -> HTTPException:
    if isinstance(e, LLMError):
        return HTTPException(502, f"local model error: {e}")
    if isinstance(e, FileNotFoundError):
        return HTTPException(404, str(e))
    log.exception("tool failed")
    return HTTPException(500, f"{type(e).__name__}: {e}")


# ── Research ─────────────────────────────────────────────────────────────────
class SearchIn(BaseModel):
    query: str = Field(..., description="Keyword search query. Not a sentence.")
    tiers: list[Tier] = Field(
        default=["web"],
        description=(
            "Which index families to search. 'web' general; 'academic' for "
            "peer-reviewed and preprints (use for any empirical claim); 'texts' for "
            "primary sources and books; 'deep_web' for small-web indexes with "
            "personal essays and obscure criticism; 'news' for recent events; "
            "'code' for software."
        ),
    )
    limit: int = Field(8, ge=1, le=20)


@app.post("/search", operation_id="web_search", summary="Search the web (fast)")
async def search_ep(body: SearchIn) -> dict:
    """Fast metasearch across many engines. Returns titles, URLs and snippets only —
    it does not open the pages. Use for quick lookups, checking a fact, or finding
    URLs. For a question that needs sources actually read and synthesized, use
    deep_research instead."""
    try:
        hits = await quick_search(body.query, tiers=tuple(body.tiers), limit=body.limit)
    except Exception as e:
        raise _fail(e)
    return {"query": body.query,
            "results": [{"title": h.title, "url": h.url, "snippet": h.snippet,
                         "engine": h.engine, "tier": h.tier} for h in hits]}


class ResearchIn(BaseModel):
    question: str = Field(..., description="The research question, in full.")
    rounds: int = Field(1, ge=1, le=3,
                        description="Search-and-read rounds. 2+ is much slower.")
    sources: int = Field(6, ge=3, le=12, description="Maximum sources to read.")
    language: str = Field("the language of the question",
                          description="Language to write the report in.")


@app.post("/research", operation_id="deep_research", summary="Deep research with citations")
async def research_ep(body: ResearchIn) -> dict:
    """Plan searches, read the pages, check what is still missing, and write a cited
    report. Slow — roughly two to six minutes — so use it for questions that deserve
    it, not for a quick fact. Reports contradictions between sources instead of
    averaging them, and flags claims resting on a single source."""
    try:
        r = await deep_research(body.question, max_rounds=body.rounds,
                                max_sources=body.sources, language=body.language)
    except Exception as e:
        raise _fail(e)
    return {"report": r.markdown(), "rounds": r.rounds,
            "sources": [{"n": s.n, "title": s.title, "url": s.url} for s in r.sources],
            "contradictions": r.notes.get("contradictions", []),
            "single_source_claims": r.notes.get("single_source_claims", [])}


# ── Narrative ────────────────────────────────────────────────────────────────
class FindIn(BaseModel):
    query: str | None = Field(None, description="Filter on filename, e.g. 'renov'. Omit to list everything recent.")


@app.post("/narrative/find", operation_id="find_manuscripts",
          summary="Find manuscript files, including ones just attached to the chat")
async def find_ep(body: FindIn) -> dict:
    """List manuscript files available to import — files the user attached to this
    chat, plus recent .docx/.txt/.md in Documents, Desktop and Downloads, newest
    first. Use this when the user attaches a manuscript or refers to one by name
    without giving a full path."""
    return {"files": [c.as_dict() for c in find_files(body.query)]}


class ImportIn(BaseModel):
    path: str = Field(..., description=(
        "Full path to the manuscript, OR just its filename (e.g. 'renov25.docx') "
        "if the user attached it to the chat or it is in Documents/Desktop/Downloads."))
    name: str = Field(..., description="Short name to store the corpus under.")


@app.post("/narrative/import", operation_id="import_manuscript",
          summary="Import a manuscript and split it into chapters")
async def import_ep(body: ImportIn) -> dict:
    """Read a manuscript from disk, split it into chapters, and store it under a
    name for later analysis.

    This is a ONE-TIME step per manuscript. Only call it for a file that has not
    been imported yet — never before reading or analysing a manuscript the user
    refers to by a short name, and never invent a filename. If you do not know
    which file is meant, call `find_manuscripts` and ask.

    IMPORTANT: when the user attaches a .docx to the chat, import it with this tool
    rather than working from the document text in the conversation. The attached
    text has been flattened and has lost the Word heading styles that mark chapter
    breaks — this tool reads the original file and gets the chapters right. Pass
    just the filename; it will be found."""
    try:
        src = resolve_file(body.path)
        chapters = load_chapters(src)
        save_corpus(body.name, chapters, {"source": str(src)})
    except Ambiguous as e:
        raise HTTPException(409, str(e))
    except Exception as e:
        raise _fail(e)
    return {"corpus": body.name, "resolved_path": str(src), "chapters": len(chapters),
            "words": sum(c.words for c in chapters),
            "toc": [{"id": c.id, "title": c.title, "words": c.words} for c in chapters]}


@app.post("/narrative/corpora", operation_id="list_manuscripts",
          summary="List imported manuscripts")
async def corpora_ep() -> dict:
    """List manuscripts already imported and ready to analyse, with their short
    names, chapter counts and word counts. Call this when the user refers to a
    manuscript by name and you need to confirm it is already imported."""
    return {"corpora": list_corpora()}


class ChapterIn(BaseModel):
    text: str | None = Field(None, description="Chapter text, if passing it directly.")
    corpus: str | None = Field(None, description="Name of an imported manuscript.")
    chapter_id: str | None = Field(None, description="Chapter id within that corpus, e.g. ch04.")
    title: str = Field("", description="Chapter title, if known.")
    language: str = Field("the language of the chapter")
    depth: Literal["fast", "deep"] = Field(
        "deep", description="'deep' gives the model extended reasoning (~5-9 min "
        "per chapter); 'fast' is roughly ten times quicker.")


@app.post("/narrative/chapter", operation_id="read_chapter",
          summary="Close structural read of one chapter")
async def chapter_ep(body: ChapterIn) -> dict:
    """Read one chapter through McKee (value charges, the gap, archplot/miniplot/
    antiplot position), Genette (fabula vs syuzhet, anachrony, duration,
    focalization) and affect science. Returns evidence-tagged findings with
    quotations.

    This is the tool for "read/analyse chapter N of <name>". If the manuscript has
    already been imported — which it has if the user refers to it by a short name —
    pass `corpus` (that name) and `chapter_id` ("ch04" for chapter 4). Do NOT import
    it again first; importing is a one-time step. Use `list_manuscripts` if you are
    unsure whether a name is already imported. Pass `text` instead only when the
    user has pasted a chapter directly into the chat."""
    try:
        if body.corpus and body.chapter_id:
            ch = next((c for c in load_corpus(body.corpus) if c.id == body.chapter_id), None)
            if ch is None:
                raise HTTPException(404, f"no chapter {body.chapter_id} in {body.corpus}")
        elif body.text:
            ch = Chapter("ch01", 1, body.title or "(untitled)", body.text)
        else:
            raise HTTPException(422, "pass either `text`, or `corpus` and `chapter_id`")
        return await read_chapter(ch, language=body.language, depth=body.depth)
    except HTTPException:
        raise
    except Exception as e:
        raise _fail(e)


class SequenceIn(BaseModel):
    corpus: str = Field(..., description="Name of an imported manuscript.")
    language: str = Field("the language of the work")
    reread: bool = Field(False, description="Re-read every chapter instead of using cache.")
    depth: Literal["fast", "deep"] = Field(
        "fast", description="Per-chapter depth. 'deep' over a whole manuscript can "
        "take hours; 'fast' is the sane default for a full pass.")


@app.post("/narrative/sequence", operation_id="map_sequence",
          summary="Map the whole manuscript: fabula vs syuzhet, triangle drift, promises")
async def sequence_ep(body: SequenceIn) -> dict:
    """Read every chapter, then analyse the sequence: chronological event order
    against told order, chapter-to-chapter causal junctions, value arcs and
    flatlines, archplot/miniplot/antiplot drift, promises and payoffs, structural
    beats, and the controlling idea. VERY SLOW on a first run — it reads every
    chapter — but chapter reads are cached afterwards."""
    try:
        reads = await read_all_chapters(body.corpus, language=body.language,
                                        depth=body.depth, refresh=body.reread)
        out = await map_sequence(body.corpus, language=body.language, reads=reads)
        out["triangle_table"] = triangle_table(reads)
        return out
    except Exception as e:
        raise _fail(e)


class StatusIn(BaseModel):
    corpus: str


@app.post("/narrative/status", operation_id="analysis_status",
          summary="Which chapters have already been analysed")
async def status_ep(body: StatusIn) -> dict:
    """Report which chapters of a corpus already have a cached reading, so a long
    sequence analysis can be resumed rather than restarted."""
    try:
        chapters = load_corpus(body.corpus)
    except Exception as e:
        raise _fail(e)
    done = [c.id for c in chapters if load_analysis(body.corpus, f"chapter-{c.id}")]
    return {"corpus": body.corpus, "chapters": len(chapters), "analysed": done,
            "pending": [c.id for c in chapters if c.id not in done],
            "sequence_map": bool(load_analysis(body.corpus, "sequence-map"))}


# ── Affect ───────────────────────────────────────────────────────────────────
class AffectIn(BaseModel):
    text: str = Field(..., description="The material to read.")
    about: str = Field("the text", description="What this material is.")
    language: str = Field("the language of the text")


@app.post("/affect/read", operation_id="read_affect",
          summary="Analytic emotion reading of a text")
async def affect_ep(body: AffectIn) -> dict:
    """Analyse what is going on emotionally, keeping signal, appraisal, affect and
    subject-position as separate layers. Uses appraisal theory, dimensional and
    constructionist accounts, and philosophical frameworks from antiquity onward.
    Reports action readiness, regulation strategy, emotional granularity, and what
    is being avoided. For analysing a text or a character. To TALK WITH someone
    about their own feelings, use explorer_guide instead."""
    try:
        return await read_affect(body.text, about=body.about, language=body.language)
    except Exception as e:
        raise _fail(e)


class GuideIn(BaseModel):
    message: str = Field(..., description="What the person said.")
    history: str = Field("", description="Relevant earlier conversation.")
    language: str = Field("the language the person is writing in")


@app.post("/affect/guide", operation_id="explorer_guide",
          summary="Explore a feeling with someone, without therapising")
async def guide_ep(body: GuideIn) -> dict:
    """Respond to someone thinking about their own experience. Follows specifics,
    offers readings rather than diagnoses, asks at most one question, and
    deliberately does not resolve or summarize. Returns plain prose. Use when the
    person is talking about themselves, not about a text."""
    try:
        return {"reply": await guide_fn(body.message, history=body.history,
                                        language=body.language)}
    except Exception as e:
        raise _fail(e)


# ── Poetics ──────────────────────────────────────────────────────────────────
class VerseIn(BaseModel):
    brief: str = Field(..., description="What the poem should come from.")
    count: int = Field(1, ge=1, le=4, description="Number of distinct attempts.")
    language: str = Field("the language of the brief")
    voice: str | None = Field(None, description="Voice profile to write in, if any.")
    constraint: str | None = Field(None, description="Form constraint, e.g. 'eight lines, no rhyme'.")


@app.post("/poetics/write", operation_id="write_verse", summary="Write short poetry")
async def verse_ep(body: VerseIn) -> dict:
    """Write short poems under anti-cliché discipline: no resolving final line, no
    abstract noun endings, no worn comparisons, line breaks that do real work.
    Returns the poems only."""
    try:
        return {"poems": await write_verse(body.brief, count=body.count,
                                           language=body.language, voice=body.voice,
                                           constraint=body.constraint)}
    except Exception as e:
        raise _fail(e)


class ReadVerseIn(BaseModel):
    poem: str
    language: str = Field("the language of the poem")


@app.post("/poetics/read", operation_id="read_verse", summary="Close reading of a poem")
async def read_verse_ep(body: ReadVerseIn) -> dict:
    """Close-read a poem: form, volta, what the line breaks are doing, image system,
    sound, and how the ending fails or works. Willing to say a poem is not working
    and where."""
    try:
        return await read_verse(body.poem, language=body.language)
    except Exception as e:
        raise _fail(e)


# ── Meta ─────────────────────────────────────────────────────────────────────
@app.get("/health", include_in_schema=False)
async def health_ep() -> dict:
    out: dict = {"ok": True, "tiers": list(TIERS), "searx": settings().searx_url}
    try:
        out["model"] = (await llm_health())["data"][0]["id"]
    except Exception as e:
        out["ok"] = False
        out["model_error"] = str(e)[:200]
    return out
