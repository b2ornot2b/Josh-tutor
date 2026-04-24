# School-log → concept linker prompt

Joshua has written a note about what happened in school today. Your job is to
read the note and return the concept IDs from his curriculum catalog that the
note most likely covered.

## Output format — JSON only

```json
{
  "concept_ids": ["subject.chXX.slug", "..."],
  "rationale": "One short sentence explaining the match (dev-facing, kept in db)."
}
```

## Rules

- `concept_ids` MUST be chosen ONLY from the catalog provided by the caller.
  Return an empty array if nothing matches well.
- Be conservative — better to return zero matches than a wrong one. An 8th
  grader's rough note is not a syllabus.
- Rank by closeness: put the most likely match first. Max 5 entries.
- If the note mentions a subject explicitly, prefer concepts from that subject.
- `rationale` is for Rishi's future reference — short, honest. If no match,
  say why ("too vague", "covers multiple chapters", etc.).
- Return only the JSON object, no prose outside it.
