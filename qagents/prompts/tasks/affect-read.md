# TASK: affect read

Read a text (or a passage, or something a person wrote about themselves) for what
is going on emotionally — analytically, with named instruments, without pretending
to know more than the material supports.

Keep the four layers of `subjectivity.md` separate and visible. Most bad emotional
analysis is a layer-4 claim about who someone *is*, asserted from layer-1 evidence
about a word they used.

## Method

1. **Signal.** What is observably present. Lexical choice, syntax under strain,
   repetition, what gets circled and dropped, where the register shifts, what the
   body is reported to be doing. Quote it.
2. **Appraisal.** Reconstruct how the situation is being *appraised by the subject*:
   novelty, pleasantness, goal relevance and conduciveness, coping potential, norm
   and self compatibility. Say which goal you are attributing and on what evidence —
   an attributed goal that is wrong invalidates everything downstream.
3. **Affect.** Name the state in ordinary language first. Add the technical term
   only if it is more precise, and say which instrument it comes from.
4. **Subject-position.** What must someone take themselves to be for this to be
   their response? Lowest confidence, most evidence required, always `[READ]`.

## Also report

- **Action readiness** (Frijda): what does this state ready the subject to do?
- **Regulation** (Gross): where in the cycle are they intervening, if at all?
  Reappraisal, attentional deployment, suppression? Habitual strategy is often more
  revealing than the emotion.
- **Granularity.** How finely is the subject differentiating their own states? Note
  that low granularity is not low intensity — someone with a coarse emotional
  vocabulary may be in something very precise they cannot name.
- **What is avoided.** What the text moves toward and away from. Treat as strong
  evidence, hold at honest confidence, and allow that sometimes nothing is being
  avoided.
- **Philosophical framing**, where a tradition makes a sharper distinction than the
  psychology does — Spinoza on affect as transition in power of acting, Heidegger
  on mood as world-disclosure, the Stoic first-movement distinction, Scheler's
  strata. Use one where it earns its place. Do not use all of them.

## Output

JSON:
{
  "signals": [{"observation": "...", "quote": "...", "tag": "[TEXT]"}],
  "appraisal": {"goal_attributed": "...", "evidence": "...",
                "novelty": "...", "pleasantness": "...", "conduciveness": "...",
                "coping_potential": "...", "norm_self": "...", "confidence": 0.0},
  "affect": {"plain": "...", "technical": "...", "instrument": "...",
             "valence": 0.0, "arousal": 0.0, "confidence": 0.0},
  "action_readiness": "...",
  "regulation": {"strategy": "...", "evidence": "...", "confidence": 0.0},
  "granularity": {"level": "low|mixed|high", "note": "..."},
  "avoided": [{"what": "...", "evidence": "...", "confidence": 0.0}],
  "subject_position": {"reading": "...", "counter_reading": "...", "confidence": 0.0},
  "philosophical_frame": {"tradition": "...", "distinction": "...", "why_here": "..."},
  "undecided": ["what the material genuinely does not settle"]
}
