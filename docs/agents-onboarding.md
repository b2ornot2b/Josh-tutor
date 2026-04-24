# Agents Onboarding — Josh Tutor

This doc orients a new subagent (or a human contributor) to the project. Read before touching code.

## What you are working on

Josh Tutor is a kiosk-mode AI tutor for Joshua, an 8th-grade CBSE student at The King's School, Goa.

- Raspberry Pi runs Chromium fullscreen against the Mac Studio backend
- Mac Studio M3 Ultra runs FastAPI + ChromaDB + local Gemma-31B via omlx
- LLM: OpenAI-compatible at `https://b2studio.tail2e8f81.ts.net:8001/v1` (see `llm.yaml`)

## Read these first (in order)

1. `/AGENTS.md` — architecture, tech stack, env vars
2. `/llm.yaml` and `/docs/llm.md` — LLM endpoint, models, examples
3. `/home/sandbox/.claude/plans/understand-the-project-and-hashed-patterson.md` — the execution plan (waves, file ownership, contracts)

## Non-negotiable rules

- **File isolation:** within a wave, never write files outside your task's ownership list
- **API routes are auth-agnostic** from Wave 0 onward — use `current_identity` dependency; never 401
- **UI is responsive from Wave 0** — mobile (default), tablet (`md:`), desktop (`lg:`). No fixed widths
- **Design tokens are authoritative** — use Tailwind utilities that wrap the tokens (`bg-bg`, `text-ink`, `text-accent`, `bg-highlight`, `shadow-card`, `rounded-default`)
- **Persona is single-source** — all LLM calls compose the system prompt via `services/persona.compose_system_prompt()` (Wave 1D). Never hand-roll a system prompt after Wave 1.

## Environment

- Python 3.11+ (backend)
- Node 20+ (frontend)
- `backend/.env` (copy from `.env.example`) overrides `llm.yaml` values

## Running locally

```bash
bash scripts/setup.sh    # venv + deps (one-time)
bash scripts/start.sh    # backend :8001 + frontend :5173
```

## Where tasks live

- Plan file: `/home/sandbox/.claude/plans/understand-the-project-and-hashed-patterson.md`
- Task list in the orchestrator session (`TaskList` tool)

## Reporting out

When a subagent task completes, report:

1. Files changed (plain list)
2. Any deviations from the spec (with reasons)
3. A 3-line smoke-test command the orchestrator can run
