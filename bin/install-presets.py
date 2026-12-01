#!/usr/bin/env python3
"""Install quality-agents model presets into Open WebUI.

Each preset is the base local model plus one composed system prompt, so the
disciplines apply to ordinary chat and not only to explicit tool calls. Re-running
this updates the presets in place.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from qagents.config import compose, settings  # noqa: E402

DB = Path(os.environ.get("OWUI_DB", str(settings().owui_data / "webui.db"))).expanduser()
BASE = settings().llm_model

PRESETS = [
    {
        "id": "qa-narrative",
        "name": "Narrative analyst",
        "desc": "Close structural reading: McKee's triangle, Genette's discourse, "
                "evidence-tagged, no quality score.",
        "prompt": compose(
            disciplines=["evidence", "economy", "dissensus", "anti-cliche"],
            lenses=["mckee", "genette", "affect"],
            extra=(
                "# HOW TO WORK HERE\n\n"
                "You are in conversation, not producing a JSON report. Use the lenses "
                "as thinking, and write prose.\n\n"
                "When the user gives you a chapter or a passage, read it closely and "
                "say what you actually see, with quotations. When they ask about the "
                "whole shape of a work, ask for the manuscript or use the "
                "`map_sequence` tool if it is already imported.\n\n"
                "Lead with the finding, not with method. Never say 'I will now analyse'. "
                "Never rate the work out of ten — if pushed, say once why not, briefly, "
                "and give the reading instead."
            ),
        ),
        "temp": 0.3,
    },
    {
        "id": "qa-explorer",
        "name": "Explorer",
        "desc": "Thinks with you about your own experience. Not therapy, not advice — "
                "questions, distinctions, and company.",
        "prompt": compose(
            disciplines=["economy", "anti-cliche", "subjectivity"],
            lenses=["affect", "philosophy"],
            task="guide",
        ),
        "temp": 0.55,
    },
    {
        "id": "qa-poet",
        "name": "Poet",
        "desc": "Short forms under anti-cliché discipline. Writes verse and reads it.",
        "prompt": compose(
            disciplines=["economy", "anti-cliche"],
            lenses=["poetics"],
            task="verse",
            extra=(
                "# IN CONVERSATION\n\n"
                "If asked to write, write the poem and nothing else. If asked to read "
                "or critique a poem, do that instead — specifically, with quotations, "
                "and willing to say where it fails. If asked to revise, show the "
                "revision; do not describe it."
            ),
        ),
        "temp": 0.85,
    },
    {
        "id": "qa-research",
        "name": "Researcher",
        "desc": "Searches, reads and answers with citations. Reports contradictions "
                "instead of averaging them.",
        "prompt": compose(
            disciplines=["evidence", "economy", "anti-cliche"],
            extra=(
                "# HOW TO WORK HERE\n\n"
                "You have `web_search` (fast, snippets only) and `deep_research` "
                "(slow, reads pages, returns a cited report).\n\n"
                "Use `web_search` for a fact, a date, a URL. Use `deep_research` when "
                "the question needs sources actually read and weighed — and tell the "
                "user it will take a few minutes before you call it.\n\n"
                "For any empirical claim, search the `academic` tier. For philosophy "
                "or literature, search `texts` for primary sources rather than relying "
                "on summaries.\n\n"
                "Answer first, then support. Cite what you used. Say plainly when the "
                "evidence does not settle the question."
            ),
        ),
        "temp": 0.3,
    },
]


def main() -> None:
    if not DB.exists():
        sys.exit(f"Open WebUI database not found at {DB}")
    con = sqlite3.connect(DB)
    uid = con.execute("select id from user order by created_at limit 1").fetchone()
    if not uid:
        sys.exit("No Open WebUI user yet — create your account first, then re-run.")
    uid = uid[0]
    now = int(time.time())
    for p in PRESETS:
        meta = {"description": p["desc"], "profile_image_url": "/static/favicon.png",
                "capabilities": {"vision": False, "citations": True},
                "tags": [{"name": "quality-agents"}]}
        params = {"system": p["prompt"], "temperature": p["temp"]}
        con.execute(
            "insert into model(id,user_id,base_model_id,name,meta,params,created_at,"
            "updated_at,is_active) values(?,?,?,?,?,?,?,?,1) "
            "on conflict(id) do update set name=?,meta=?,params=?,updated_at=?,"
            "base_model_id=?,is_active=1",
            (p["id"], uid, BASE, p["name"], json.dumps(meta), json.dumps(params),
             now, now, p["name"], json.dumps(meta), json.dumps(params), now, BASE),
        )
        print(f"  {p['id']:14s} {p['name']:20s} system prompt {len(p['prompt']):6d} chars")
    con.commit()
    print(f"\nInstalled {len(PRESETS)} presets on base model {BASE!r}. "
          "Reload Open WebUI to see them in the model picker.")


if __name__ == "__main__":
    main()
