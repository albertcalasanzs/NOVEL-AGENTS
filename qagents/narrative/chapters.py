"""Ingest manuscripts and split them into chapters."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from ..config import VAR

CORPORA = VAR / "corpora"
CORPORA.mkdir(parents=True, exist_ok=True)

# Ordered by specificity: an explicit "Capítulo 4" heading wins over a bare number.
HEADING_PATTERNS = [
    re.compile(r"^\s*(?:cap[íi]tulo|chapter|cap\.)\s*([0-9]+|[ivxlcdm]+)\b.*$", re.I),
    re.compile(r"^\s*(?:parte|part|libro|book)\s+([0-9]+|[ivxlcdm]+)\b.*$", re.I),
    re.compile(r"^\s*([0-9]{1,3})\s*$"),
    re.compile(r"^\s*([IVXLCDM]{1,7})\s*$"),
]


@dataclass
class Chapter:
    id: str
    index: int
    title: str
    text: str

    @property
    def words(self) -> int:
        return len(self.text.split())


def read_source(path: str | Path) -> str:
    p = Path(path).expanduser()
    if not p.exists():
        raise FileNotFoundError(p)
    if p.suffix.lower() == ".docx":
        import docx  # python-docx

        return "\n".join(par.text for par in docx.Document(str(p)).paragraphs)
    return p.read_text(encoding="utf-8", errors="replace")


def _chapters_from_docx(path: Path) -> list[Chapter] | None:
    """Split a .docx on Word heading styles.

    Strongly preferred over text matching when available. A typeset manuscript
    usually carries its chapter titles as Heading styles and NOT as text
    containing the word "Capítulo" — the only place that word appears is the
    auto-generated table of contents, so a regex splitter finds the TOC, splits
    there, and returns the whole body as one chapter.
    """
    import docx

    doc = docx.Document(str(path))
    paras = [(p.style.name or "", p.text) for p in doc.paragraphs]
    heads = [
        i for i, (st, tx) in enumerate(paras)
        if st.lower().startswith(("heading", "título", "titulo"))
        and not st.lower().startswith("toc")
        and tx.strip()
    ]
    if len(heads) < 2:
        return None
    out: list[Chapter] = []
    for n, start in enumerate(heads):
        end = heads[n + 1] if n + 1 < len(heads) else len(paras)
        body = "\n".join(
            tx for st, tx in paras[start + 1 : end] if not st.lower().startswith("toc")
        ).strip()
        if not body:
            continue
        out.append(Chapter(f"ch{len(out)+1:02d}", len(out) + 1,
                           paras[start][1].strip(), body))
    return out or None


def load_chapters(path: str | Path, *, min_words: int = 150) -> list[Chapter]:
    """Split a manuscript into chapters, using the best signal the format offers."""
    p = Path(path).expanduser()
    if p.suffix.lower() == ".docx":
        by_style = _chapters_from_docx(p)
        if by_style:
            return by_style
    return split_chapters(read_source(p), min_words=min_words)


def split_chapters(text: str, *, min_words: int = 150) -> list[Chapter]:
    """Split on heading lines, merging fragments too short to be chapters.

    Short fragments are merged forward rather than dropped: an epigraph or a
    one-line section break is part of the chapter that follows it, and dropping
    it silently loses text the analysis is supposed to see.
    """
    lines = text.splitlines()
    marks: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        if len(line.strip()) > 80:
            continue
        for pat in HEADING_PATTERNS:
            if pat.match(line.strip()):
                marks.append((i, line.strip()))
                break
    if not marks:
        return [Chapter("ch01", 1, "(untitled)", text.strip())]

    chunks: list[tuple[str, str]] = []
    for n, (start, title) in enumerate(marks):
        end = marks[n + 1][0] if n + 1 < len(marks) else len(lines)
        body = "\n".join(lines[start + 1 : end]).strip()
        chunks.append((title, body))

    out: list[Chapter] = []
    carry_title, carry_body = "", ""
    for title, body in chunks:
        body = (carry_body + "\n\n" + body).strip() if carry_body else body
        title = carry_title or title
        if len(body.split()) < min_words:
            carry_title, carry_body = title, body
            continue
        carry_title, carry_body = "", ""
        out.append(Chapter(f"ch{len(out)+1:02d}", len(out) + 1, title, body))
    if carry_body:
        if out:
            out[-1] = Chapter(out[-1].id, out[-1].index, out[-1].title,
                              out[-1].text + "\n\n" + carry_body)
        else:
            out.append(Chapter("ch01", 1, carry_title or "(untitled)", carry_body))
    return out


# ── Corpus persistence ───────────────────────────────────────────────────────
def corpus_dir(name: str) -> Path:
    safe = re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-") or "corpus"
    d = CORPORA / safe
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_corpus(name: str, chapters: list[Chapter], meta: dict | None = None) -> Path:
    d = corpus_dir(name)
    (d / "chapters.json").write_text(
        json.dumps([asdict(c) for c in chapters], ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    (d / "meta.json").write_text(
        json.dumps({"name": name, "chapters": len(chapters),
                    "words": sum(c.words for c in chapters), **(meta or {})},
                   ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    return d


def load_corpus(name: str) -> list[Chapter]:
    f = corpus_dir(name) / "chapters.json"
    if not f.exists():
        raise FileNotFoundError(f"no corpus named {name!r}. Import one first.")
    return [Chapter(**c) for c in json.loads(f.read_text(encoding="utf-8"))]


def list_corpora() -> list[dict]:
    out = []
    for d in sorted(CORPORA.iterdir()) if CORPORA.exists() else []:
        m = d / "meta.json"
        if m.exists():
            out.append(json.loads(m.read_text(encoding="utf-8")))
    return out


def save_analysis(name: str, key: str, data: dict) -> Path:
    d = corpus_dir(name) / "analysis"
    d.mkdir(exist_ok=True)
    f = d / f"{key}.json"
    f.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return f


def load_analysis(name: str, key: str) -> dict | None:
    f = corpus_dir(name) / "analysis" / f"{key}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
