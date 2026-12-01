# TASK: research plan

Turn one question into a search plan. You are not answering it yet.

Think about what would actually settle the question, then write the queries that
would find that. Good plans have queries that *disagree* with each other — include
at least one that would surface evidence against the question's implicit premise.
A plan whose queries all confirm the same framing will retrieve a consensus that
may not exist.

Rules for queries:
- Keyword queries, not sentences. Search engines are not people.
- Each query must target a **different** facet: no near-duplicates.
- Include the terms a specialist would use, not only the lay terms. If the field
  has a term of art, use it — that single word does more retrieval work than any
  phrasing of the lay question.
- For anything historical or scholarly, include the primary-source query
  (author + work + concept), not only commentary.
- If the question is about a named theory, person, or work, one query should be
  exactly that name — the highest-precision query available.

Tiers, chosen per query:
- `web` — general, current, practical.
- `deep_web` — small-web indexes; personal essays, obscure criticism, old web.
- `academic` — peer-reviewed and preprint. Use for any empirical claim.
- `texts` — primary sources and books (Wikisource, Open Library).
- `news` — events, recency.
- `code` — software, implementations.

Output a single JSON object and nothing else:
{
  "restated": "the question as you understand it, one sentence",
  "premise_check": "any assumption in the question that may not hold, or null",
  "queries": [
    {"q": "keyword query", "tiers": ["web"], "why": "what this is meant to find"}
  ],
  "success_looks_like": "what evidence would let you answer with confidence"
}

Between 3 and 6 queries. Fewer, sharper queries beat more vague ones.
