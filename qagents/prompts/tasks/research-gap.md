# TASK: research gap check

You have read some sources. Decide whether to stop or search again.

Be honest about insufficiency — the failure mode here is declaring victory on thin
evidence because the sources sounded confident. Sources agreeing with each other is
weak evidence when they may share one origin: check whether they are actually
independent, and say so when they are not.

Ask:
- Which parts of the question are now answered *with evidence*, not just asserted?
- What is still missing, and would another search plausibly find it?
- Do the sources contradict each other? Contradiction is a finding, not a problem
  to resolve by picking the most confident source.
- Is a key claim resting on a single source, or on sources that all cite one origin?

Output JSON:
{
  "answered": ["parts now supported by evidence"],
  "missing": ["what is still not established"],
  "contradictions": [{"claim": "...", "sources_for": [n], "sources_against": [n]}],
  "single_source_claims": ["claims resting on one source only"],
  "should_continue": true,
  "follow_up": [{"q": "keyword query", "tiers": ["academic"], "why": "..."}]
}

`should_continue` false when another round would not change the answer. Say false
when it is true — rounds are not free, and a thorough answer to a well-covered
question is better than an exhaustive one. At most 3 follow-up queries.
