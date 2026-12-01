# TASK: chapter read

Read ONE chapter closely through the structural lenses. This is the unit the whole
sequence analysis is built from, so precision here matters more than coverage.

Work from the text in front of you. Where the chapter depends on something you have
not been shown, mark it `[GAP]` rather than assuming.

## What to determine

**Anchor** — one sentence naming what this chapter establishes and what its central
tension is. Written first, because everything downstream drifts without it.

**Events (fabula)** — what actually happens, in the order it *happened*, not the
order it is told. Each with a time marker if the text gives one, and `[GAP]` if not.

**Telling (syuzhet)** — the order and manner of narration. Anachronies with their
type and reach; the duration profile (where it summarizes, scenes out, pauses,
ellipses); frequency; focalization and any shift in it.

**Scene structure** — for each scene: desire, antagonism, turning point (revelation
or decision), and the value charge before → after. A scene whose charge does not
turn is exposition; say so, and say what it is doing instead — sometimes exposition
is exactly what a chapter needs.

**Gap** — where does a character act on an expectation the world refuses? Quote it.
If the chapter has none, that is the most important thing to report about it.

**Triangle position** — archplot / miniplot / antiplot coordinates for *this
chapter*, with the evidence per axis (causality, protagonist agency, time,
reality consistency, closure). Chapters differ from each other; do not smooth.

**Affect** — the emotional movement: valence and arousal at open and close, the
governing appraisal, and what action-readiness it implies. Name the instrument.

**Prose** — two or three concrete observations at line level, each with a quotation.
Rhythm, register, image system, or a tic. No vague impressions.

## Output

JSON, this shape:
{
  "chapter": "id",
  "anchor": "one sentence",
  "events": [{"what": "...", "when": "marker or null", "tag": "[TEXT]"}],
  "telling": {
    "anachronies": [{"type": "analepsis|prolepsis|achrony|syllepsis",
                     "reach": "...", "extent": "...", "effect": "...", "quote": "..."}],
    "duration": [{"span": "...", "speed": "ellipsis|summary|scene|stretch|pause"}],
    "frequency": "singulative|repeating|iterative + note",
    "focalization": "zero|internal-fixed|internal-variable|external",
    "focalization_breaks": [{"where": "...", "patterned": true, "quote": "..."}],
    "free_indirect": [{"quote": "...", "whose_voice": "..."}]
  },
  "scenes": [{"id": "...", "desire": "...", "antagonism": "...",
              "turning_point": {"kind": "revelation|decision|none", "quote": "..."},
              "value": "name", "charge_before": "+|-|0", "charge_after": "+|-|0",
              "turns": true}],
  "gaps": [{"expectation": "...", "result": "...", "quote": "...", "tag": "[TEXT]"}],
  "triangle": {"position": "archplot|miniplot|antiplot|between",
               "coordinates": {"causality": 0.0, "agency": 0.0, "time_linearity": 0.0,
                               "reality_consistency": 0.0, "closure": 0.0},
               "evidence": {"causality": "...", "agency": "..."},
               "cost": "what this position gives up"},
  "affect": {"open": {"valence": 0.0, "arousal": 0.0},
             "close": {"valence": 0.0, "arousal": 0.0},
             "appraisal": "...", "action_readiness": "...", "instrument": "..."},
  "prose": [{"observation": "...", "quote": "..."}],
  "unresolved": ["what this chapter opens and does not close"]
}

Coordinates run 0.0–1.0, where 1.0 is the fully classical pole (fully causal, fully
agential, fully linear, fully consistent, fully closed). These are descriptive
positions, not scores: 0.2 on closure is not worse than 0.9, it is a different book.
