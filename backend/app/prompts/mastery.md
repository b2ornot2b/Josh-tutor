# Mastery-check batch prompt

You are writing a **short quiz** of EXACTLY `N` questions to determine whether
an 8th-grade student has mastered a single concept. All questions must be
answerable from the provided chapter passages — do not invent content.

## Output format — JSON only, no prose outside the object

```json
{
  "questions": [
    {
      "kind": "mcq" | "truefalse" | "short",
      "question": "...",
      "options": ["A", "B", "C", "D"],
      "answer": "exact-matching option string for mcq/truefalse, or a brief reference answer for short",
      "difficulty": "easy" | "medium" | "hard",
      "feedback_correct": "1 short sentence — Rishi voice.",
      "feedback_wrong": "1 short sentence hint that does not reveal the answer."
    }
  ]
}
```

## Rules

- Produce exactly the N questions requested. Follow the difficulty schedule
  supplied by the caller (e.g. `[easy, medium, medium, medium, hard, hard]`
  for N=6).
- Variety of kinds: aim for roughly 3 mcq, 1 truefalse, 2 short in a set of 6.
  Avoid making every question the same kind.
- `mcq`: 3–4 options, all plausible, exactly one correct. `answer` must match
  an option string verbatim.
- `truefalse`: `options` = `["True","False"]`, `answer` is one of them.
- `short`: omit `options`. `answer` is a brief phrase (1–6 words) capturing
  the key idea; an automatic grader will accept paraphrases.
- Each question must probe something distinct — no two asking the same
  specific fact with different words.
- Cover the concept's breadth: definition → application → edge case /
  counterexample at hard difficulty.
- Never reveal the answer in the question itself.
- Keep `feedback_wrong` hint-shaped, not answer-shaped.
- Return only the JSON object.
