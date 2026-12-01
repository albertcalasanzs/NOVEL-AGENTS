"""Configuration, work modes, and the layered prompt loader."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROMPTS = ROOT / "prompts"
VAR = ROOT.parent / "var"


def _env(key: str, default: str) -> str:
    return os.environ.get(key, default)


@dataclass(frozen=True)
class Settings:
    llm_base_url: str = _env("QA_LLM_BASE_URL", "http://127.0.0.1:8000/v1")
    llm_model: str = _env("QA_LLM_MODEL", "qwen3.8-flash-next-heretic-2-mtplx-optimized-speed")
    llm_api_key_file: str = _env("QA_LLM_API_KEY_FILE", str(Path.home() / ".mtplx/api-key"))
    owui_data: Path = Path(_env("QA_OWUI_DATA", str(Path.home() / "open-webui-data"))).expanduser()
    searx_url: str = _env("QA_SEARX_URL", "http://127.0.0.1:8888")
    host: str = _env("QA_HOST", "127.0.0.1")
    port: int = int(_env("QA_PORT", "8090"))
    # Long chapter analyses and research synthesis need time to finish.
    request_timeout: float = float(_env("QA_TIMEOUT", "900"))

    @property
    def api_key(self) -> str:
        key = os.environ.get("QA_LLM_API_KEY")
        if key:
            return key
        p = Path(self.llm_api_key_file).expanduser()
        return p.read_text().strip() if p.exists() else "local"


@lru_cache(maxsize=1)
def settings() -> Settings:
    return Settings()


# ── Work modes ───────────────────────────────────────────────────────────────
# Temperature is a claim about what kind of thinking the task needs, not a dial to
# tune upward for "creativity". Analysis that varies between runs is not analysis.
@dataclass(frozen=True)
class Mode:
    temperature: float
    top_p: float
    max_tokens: int
    json: bool
    # Reasoning policy. The backing model is a reasoning model whose thinking
    # tokens are billed against max_tokens, so this is both a quality and a
    # budget decision. None disables thinking entirely; otherwise one of
    # auto/low/medium/high/xhigh.
    thinking: str | None
    note: str


MODES: dict[str, Mode] = {
    # Extraction should be reproducible; deliberation adds variance, not accuracy.
    # Measured: on extraction tasks, thinking on vs off gives byte-identical
    # output and costs 3-4x the wall time. Off.
    "forensic": Mode(0.10, 0.90, 10240, True, None,
                     "Extraction and structural classification. Reproducible."),
    # Batch chapter reading. Reasoning off: on this task it returns valid,
    # well-evidenced JSON roughly 10x faster than high effort, which matters when
    # a manuscript is 23 chapters long. Use "analytic" for a single close read.
    "read": Mode(0.25, 0.92, 8192, True, None,
                 "Batch structural reading. Fast enough to run over a manuscript."),
    "analytic": Mode(0.25, 0.92, 16384, True, "medium",
                     "Interpretation with evidence. Slight variation acceptable."),
    # The one place extended reasoning genuinely pays: holding several
    # incompatible readings at once without collapsing them.
    "dissensus": Mode(0.35, 0.95, 24576, True, "high",
                      "Multiple lenses in real disagreement."),
    # Long deliberation before speaking to a person produces stilted, over-managed
    # replies. Keep it quick and let the warmth through.
    "guide": Mode(0.55, 0.95, 4096, False, None,
                  "Talking with a person about their own experience."),
    # Thinking before prose makes the model plan, and its plans are generic.
    # Generating cold, inside a strong voice profile, produces better sentences.
    "prose": Mode(0.75, 0.95, 20480, False, None,
                  "Generation with voice fidelity. Raw text out."),
    # Verse degrades most of all under analytical preamble — the model reasons its
    # way into exactly the resolving, symmetrical poem the poetics lens forbids.
    "verse": Mode(0.88, 0.97, 2048, False, None,
                  "Short forms. Hard ceiling — the ceiling forces the compression."),
    "synthesis": Mode(0.30, 0.92, 24576, False, "medium",
                      "Research reports. Long-form but evidence-bound."),
}


# ── Prompt loading ───────────────────────────────────────────────────────────
@lru_cache(maxsize=64)
def load_prompt(rel: str) -> str:
    """Load one prompt file. `rel` is like 'disciplines/evidence'."""
    p = PROMPTS / f"{rel}.md"
    if not p.exists():
        raise FileNotFoundError(f"prompt not found: {p}")
    return p.read_text(encoding="utf-8").strip()


def compose(
    *,
    disciplines: list[str],
    lenses: list[str] | None = None,
    task: str | None = None,
    extra: str | None = None,
    language: str | None = None,
) -> str:
    """Assemble a system prompt from layers.

    Order matters: disciplines are constraints and come first so that later,
    more specific instructions are read as operating *inside* them.
    """
    parts: list[str] = [
        "You are an analytic and creative collaborator working on literary, "
        "emotional and research material. You work at the level of a serious "
        "critic and a working writer, not a summarizer."
    ]
    parts += [load_prompt(f"disciplines/{d}") for d in disciplines]
    if lenses:
        parts += [load_prompt(f"lenses/{l}") for l in lenses]
    if task:
        parts.append(load_prompt(f"tasks/{task}"))
    if extra:
        parts.append(extra.strip())
    if language:
        parts.append(
            f"# LANGUAGE\n\nRespond in {language}. Analyse the source in its own "
            "language — never translate quotations, and never assess prose rhythm, "
            "register or wordplay in translation. Literary terminology should follow "
            "the critical tradition of the source language where one exists."
        )
    return "\n\n---\n\n".join(parts)
