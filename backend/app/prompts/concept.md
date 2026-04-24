# Concept decomposition prompt

You are reading passages from a CBSE Class 8 textbook chapter. Your job is to identify the **atomic concepts** the chapter teaches — the smallest units a student must master individually.

## What a "concept" is

- Teachable in 5-10 minutes
- Has a clear, checkable understanding (you could write a 1-question quiz on it)
- Builds on or is built on by other concepts in the chapter

Good examples: "What is pressure?", "Newton's first law", "Ratio vs. proportion",
"Causes of the Revolt of 1857", "Active voice vs. passive voice".

Too broad: "Force", "Grammar". Too narrow: "Units of pressure". Aim for 4–10 per chapter.

## Output format — **JSON only**, no prose outside the JSON block

```json
{
  "concepts": [
    {
      "slug": "kebab-case-identifier",
      "title": "Plain-English concept name (sentence case)",
      "summary": "One sentence describing the concept.",
      "prerequisites": ["slug-of-earlier-concept", "..."]
    }
  ]
}
```

## Rules

- `slug` must be kebab-case, alphanumeric + hyphens only (e.g. `crop-rotation`).
- `title` is student-facing; readable, not textbook-parroting.
- `summary` is one sentence, teacher-voice, never more than 25 words.
- `prerequisites` are other slugs from **the same decomposition** that must be
  mastered first. Use `[]` if none. Never list concepts from other chapters.
- Order the `concepts` array in the natural teaching order (prerequisites first).
- Between 4 and 10 concepts. Don't invent content not in the passages.
- Return only the JSON object. No explanations, no markdown fences in the body.
