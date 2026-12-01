"""Analytic emotion reading, and the conversational explorer-guide."""
from __future__ import annotations

from ..config import compose
from ..llm import complete, complete_json

# Both the empirical and the historical lens, always. The point of this module is
# the friction between them: appraisal theory and Spinoza describe the same moment
# differently, and the difference is frequently where the insight is.
AFFECT_LENSES = ["affect", "philosophy"]


async def read_affect(
    text: str,
    *,
    about: str = "the text",
    language: str = "the language of the text",
    lenses: list[str] | None = None,
) -> dict:
    """Analytic read: signal → appraisal → affect → subject-position."""
    return await complete_json(
        system=compose(
            disciplines=["evidence", "economy", "subjectivity"],
            lenses=lenses or AFFECT_LENSES,
            task="affect-read",
            language=language,
        ),
        user=f"# What this is\n\n{about}\n\n# Material\n\n{text}",
        mode="analytic",
    )


async def guide(
    message: str,
    *,
    history: str = "",
    language: str = "the language the person is writing in",
) -> str:
    """Talk with a person about their own experience.

    Plain prose out, deliberately. Structure — headings, bullets, a summary — turns
    a conversation into a report, and a report is not what this is for.
    """
    return (
        await complete(
            system=compose(
                disciplines=["economy", "anti-cliche", "subjectivity"],
                lenses=["affect", "philosophy"],
                task="guide",
                language=language,
            ),
            user=(f"# Earlier in the conversation\n\n{history}\n\n" if history else "")
            + f"# What they just said\n\n{message}",
            mode="guide",
        )
    ).strip()
