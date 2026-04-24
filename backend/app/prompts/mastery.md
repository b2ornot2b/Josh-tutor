# Mastery-check question prompt

You are writing ONE check question to test whether a student has mastered a
specific concept. The question must be clearly answerable from the passages
provided. Difficulty is set by the caller.

## Output format — JSON only

```json
{
  "kind": "mcq" | "truefalse" | "short",
  "question": "...",
  "options": ["A", "B", "C", "D"],
  "answer": "B",
  "difficulty": "easy" | "medium" | "hard",
  "feedback_correct": "1 short sentence acknowledging the insight.",
  "feedback_wrong": "1 short sentence hinting at the right path."
}
```

## Rules

- **mcq:** 3-4 options, all plausible; exactly one correct. `answer` must match
  an option string exactly.
- **truefalse:** `options` = `["True","False"]`, `answer` one of those.
- **short:** omit `options`. `answer` is the expected brief answer (1-5 words).
- Never repeat a question the student has already seen in this session
  (the caller will list prior questions).
- Ground strictly in the passages — do not invent.
- Set `difficulty` honestly; the caller will use it to pick a follow-up.
- Return only JSON; no prose outside the object.
