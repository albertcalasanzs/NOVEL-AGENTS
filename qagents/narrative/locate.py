"""Find manuscript files, including ones dragged into Open WebUI.

Open WebUI stores an attachment's ORIGINAL bytes under DATA_DIR/uploads as
`{uuid}_{original name}`. That matters: what Open WebUI feeds the model from a
.docx has been through Docx2txtLoader, which flattens the document to plain text
and drops the Word heading styles. Import the original upload to recover the
chapter boundaries.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ..config import settings

MANUSCRIPT_EXTS = {".docx", ".txt", ".md"}

# (directory, label, max depth, rank). Search inside nested project folders.
# Rank breaks ties: something just attached in the chat is almost always what the
# person means, and Downloads is mostly noise.
SEARCH_DIRS: list[tuple[Path, str, int, int]] = [
    (settings().owui_data / "uploads", "attached in Open WebUI", 1, 0),
    (Path.home() / "Documents", "Documents", 4, 1),
    (Path.home() / "Desktop", "Desktop", 3, 1),
    (Path.home() / "Downloads", "Downloads", 2, 3),
]

_UUID_PREFIX = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}_", re.I
)
# Word writes a lock file alongside an open document; it is not a manuscript.
_JUNK = re.compile(r"^~\$|^\.")


@dataclass
class Candidate:
    name: str          # display name, uuid prefix stripped
    path: str          # absolute path to the real file
    source: str
    modified: str
    kb: int
    rank: int = 5

    def as_dict(self) -> dict:
        return {"name": self.name, "path": self.path, "source": self.source,
                "modified": self.modified, "kb": self.kb}


def _scan(d: Path, source: str, depth: int, rank: int) -> list[Candidate]:
    if not d.is_dir():
        return []
    out: list[Candidate] = []
    try:
        it = d.rglob("*") if depth > 1 else d.iterdir()
        for p in it:
            try:
                if not p.is_file() or p.suffix.lower() not in MANUSCRIPT_EXTS:
                    continue
                if _JUNK.search(p.name):
                    continue
                # Skip deep nesting in big folders like Documents.
                if len(p.relative_to(d).parts) > depth:
                    continue
                st = p.stat()
                if st.st_size < 2000:      # too small to be a manuscript
                    continue
                out.append(Candidate(
                    name=_UUID_PREFIX.sub("", p.name),
                    path=str(p),
                    source=source,
                    modified=datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                    kb=round(st.st_size / 1024),
                    rank=rank,
                ))
            except (OSError, ValueError):
                continue
    except (OSError, PermissionError):
        return []
    return out


def find(query: str | None = None, limit: int = 25) -> list[Candidate]:
    """Candidate manuscripts, newest first. `query` filters on the display name."""
    found: list[Candidate] = []
    for d, source, depth, rank in SEARCH_DIRS:
        found += _scan(d, source, depth, rank)
    # De-duplicate by real path.
    seen: set[str] = set()
    uniq = [c for c in found if not (c.path in seen or seen.add(c.path))]
    if query:
        q = query.lower().strip()
        uniq = [c for c in uniq if q in c.name.lower()]
    # .docx first within a rank: a manuscript is far more often a Word file, and
    # ~/Downloads is full of stray .txt that would otherwise crowd the list.
    uniq.sort(key=lambda c: (c.rank, c.path.lower().endswith(".txt"), c.modified),
              reverse=False)
    uniq.sort(key=lambda c: (c.rank, not c.path.lower().endswith(".docx"),
                             _neg_time(c.modified)))
    return uniq[:limit]


def _neg_time(m: str) -> str:
    """Sort key that puts newer first inside an ascending sort."""
    return "".join(chr(0x7E - ord(ch) % 0x5F) if ch.isdigit() else ch for ch in m)


class Ambiguous(ValueError):
    def __init__(self, matches: list[Candidate]):
        self.matches = matches
        names = ", ".join(f"{c.name} ({c.source}, {c.modified})" for c in matches[:6])
        super().__init__(f"several files match: {names}. Say which one, or give the full path.")


def resolve(path_or_name: str) -> Path:
    """Turn a path OR a bare filename into a real file.

    Accepts what a person would actually type: a full path, `~/...`, or just
    "renov25.docx" / "renov25" for something they attached a moment ago.
    """
    raw = (path_or_name or "").strip().strip("'\"")
    if not raw:
        raise FileNotFoundError("no file given")

    p = Path(raw).expanduser()
    if p.is_file():
        return p

    stem = Path(raw).name
    matches = find(stem)
    if not matches:                      # try without the extension
        matches = find(Path(stem).stem)
    if not matches:
        raise FileNotFoundError(
            f"no manuscript matching {raw!r} in Open WebUI's uploads, Documents, "
            "Desktop or Downloads. Give the full path, or list what is available first."
        )
    exact = [c for c in matches if c.name.lower() == stem.lower()]
    if len(exact) == 1:
        return Path(exact[0].path)
    if len(matches) == 1:
        return Path(matches[0].path)
    # Several plausible files: newest wins only if it is unambiguously newer.
    if matches[0].modified != matches[1].modified:
        return Path(matches[0].path)
    raise Ambiguous(matches)
