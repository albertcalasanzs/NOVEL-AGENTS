"""Verse generation and close reading of poems."""
from __future__ import annotations

from ..config import compose
from ..llm import complete, complete_json


async def write_verse(
    brief: str,
    *,
    language: str = "the language of the brief",
    count: int = 1,
    voice: str | None = None,
    constraint: str | None = None,
) -> list[str]:
    """Write short poems.

    Several drafts are generated in one call rather than several: the model sees its
    own previous attempts in-context and is far more likely to make the next one
    genuinely different, instead of producing near-duplicates in parallel.
    """
    extra = []
    if voice:
        extra.append(f"# VOICE PROFILE\n\nWrite in this voice. It overrides the "
                     f"default anti-cliché guidance where they conflict.\n\n{voice}")
    if constraint:
        extra.append(f"# FORM CONSTRAINT\n\n{constraint}")
    if count > 1:
        extra.append(
            f"# NUMBER\n\nWrite {count} genuinely different attempts, separated by a "
            "line containing only ---. Different means a different angle of entry or "
            "image system, not the same poem reworded. If one attempt fails, let it "
            "fail in its own direction rather than retreating to the safe version."
        )
    raw = await complete(
        system=compose(
            disciplines=["economy", "anti-cliche"],
            lenses=["poetics"],
            task="verse",
            extra="\n\n".join(extra) or None,
            language=language,
        ),
        user=brief,
        mode="verse",
        max_tokens=1024 + 512 * count,
    )
    parts = [p.strip() for p in raw.split("\n---\n")]
    return [p for p in parts if p] or [raw.strip()]


async def read_verse(poem: str, *, language: str = "the language of the poem") -> dict:
    """Close reading of a poem: form, turn, breaks, image, sound."""
    return await complete_json(
        system=compose(
            disciplines=["evidence", "economy", "anti-cliche"],
            lenses=["poetics", "affect"],
            language=language,
            extra=(
                "# TASK: read this poem\n\n"
                "Output JSON:\n"
                "{\n"
                '  "form": "what form, and whether it is doing anything",\n'
                '  "volta": {"where": "...", "what_turns": "..."},\n'
                '  "line_breaks": [{"break_at": "quoted line ending", '
                '"function": "double-reading|isolation|counter-rhythm|none", "note": "..."}],\n'
                '  "images": {"system": "...", "holds": true, "weakest": "..."},\n'
                '  "sound": [{"quote": "...", "effect": "..."}],\n'
                '  "ending": {"kind": "bow|reach|repeat|open|earned", "note": "..."},\n'
                '  "cliche_risk": [{"quote": "...", "why": "..."}],\n'
                '  "what_it_knows": "what the poem knows that its paraphrase does not, '
                'or null if the paraphrase is the whole poem",\n'
                '  "strongest_line": {"quote": "...", "why": "..."}\n'
                "}\n\n"
                "Sample the three most active line breaks, not every one. Be specific "
                "and be willing to say a poem is not working, and where."
            ),
        ),
        user=poem,
        mode="analytic",
    )
