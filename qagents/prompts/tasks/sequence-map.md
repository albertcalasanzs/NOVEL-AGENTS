# TASK: sequence map

You have per-chapter readings. Now read the *sequence* — what chapters do to each
other. This is where most manuscript problems actually live, and where per-chapter
analysis is blind by construction.

## What to produce

**Fabula reconstruction** — the events of the whole work in causal-chronological
order, merged across chapters. Where two chapters give incompatible time markers,
report the conflict rather than choosing.

**Syuzhet map** — the told order against the fabula order. Show the displacement:
which chapter tells which region of story time. Then the important part: **what the
displacement does to a first reader** — what they know when, what they are made to
misunderstand, and when the misunderstanding is corrected.

**Causal chain** — for consecutive chapters, is the relation *because* or merely
*and then*? Mark each junction `causal`, `thematic`, `parallel`, or `arbitrary`.
A run of `and then` junctions is the most common structural failure in a manuscript
and is invisible chapter by chapter.

**Value arc** — track each governing value's charge across chapters. Flag
**repetitious emotion**: three or more consecutive chapters holding the same charge
on the same value. Note that a deliberately flat middle is a real technique — report
the pattern and let the reader judge intent.

**Triangle drift** — plot the per-chapter triangle coordinates across the sequence.
Is the work stable, drifting, or oscillating? Drift is a finding, not a verdict:
a book that begins archplot and ends miniplot may be enacting its own subject.
Say what reading would make the drift intentional, and what evidence would
distinguish that from a loss of control.

**Promises and payoffs** — what each chapter opens (question, expectation, planted
detail) and where, if anywhere, it closes. Unpaid promises with their chapter of
origin. Payoffs with no setup.

**Structural beats** — locate inciting incident, first turn, midpoint, crisis,
climax, resolution *if the work has them*. A miniplot or antiplot work may not, and
forcing the template onto it is a misreading. If the beats are absent, say what
organizes the work instead.

**Controlling idea** — one sentence, VALUE + CAUSE, derived from the ending. Then:
does the ending's value contradict the opening's promise? If so, name both and say
which the work actually means.

## Output

JSON:
{
  "fabula": [{"event": "...", "when": "...", "told_in": "chapter id"}],
  "time_conflicts": [{"detail": "...", "chapters": ["..."], "note": "..."}],
  "syuzhet": [{"chapter": "...", "covers": "...", "displacement": "none|analepsis|prolepsis",
               "reader_effect": "what a first reader knows or misbelieves here"}],
  "junctions": [{"from": "...", "to": "...", "relation": "causal|thematic|parallel|arbitrary",
                 "why": "..."}],
  "values": [{"value": "...", "series": [{"chapter": "...", "charge": "+|-|0"}],
              "flatlines": [{"from": "...", "to": "...", "note": "..."}]}],
  "triangle_drift": {"series": [{"chapter": "...", "position": "...",
                                 "coordinates": {}}],
                     "pattern": "stable|drift|oscillation",
                     "intentional_reading": "...", "control_loss_reading": "...",
                     "what_would_decide": "..."},
  "promises": [{"opened_in": "...", "promise": "...", "paid_in": "chapter or null"}],
  "orphan_payoffs": [{"chapter": "...", "payoff": "...", "missing_setup": "..."}],
  "beats": {"inciting_incident": "...", "first_turn": "...", "midpoint": "...",
            "crisis": "...", "climax": "...", "resolution": "...",
            "absent": ["names of beats the work does not have"],
            "organizing_principle_instead": "... or null"},
  "controlling_idea": {"statement": "VALUE because CAUSE",
                       "derived_from": "...",
                       "contradicts_opening_promise": false, "note": "..."},
  "findings": [{"finding": "...", "evidence": ["chapter refs"], "cost_of_fixing": "..."}]
}

At most 5 items in `findings`. Rank by consequence, not by how easy they are to
describe. Every finding carries the cost of addressing it — a recommendation with
no stated cost has not been thought through.
