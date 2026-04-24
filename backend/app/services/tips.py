"""Wait-time tip generator.

Tips are short (1-2 sentence) cards that the frontend rotates through while
it waits for slower LLM calls. Three flavors:

- `recap`     — reminder/connection from a concept Joshua has studied
- `curiosity` — "did you know" tied to his curriculum
- `mnemonic`  — memory aid for something he'll encounter soon

Tips are **pre-generated** and cached to disk (JSON per student) so requesting
them is instant. Cache auto-refreshes when older than MAX_AGE_HOURS or when
the caller passes `force=True`.
"""

from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend.app.config import settings
from backend.app.services import persona, student
from backend.app.utils.json_llm import ask_json

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "tips.md"
_CACHE_DIR = Path(settings.VECTOR_DB_PATH).parent / "tips"
MAX_AGE_HOURS = 12
DEFAULT_LIMIT = 8


@dataclass(slots=True)
class Tip:
    flavor: str                   # recap | curiosity | mnemonic
    title: str
    body: str
    tag: str | None = None
    concept_id: str | None = None


@dataclass(slots=True)
class TipCache:
    generated_at: str
    tips: list[Tip] = field(default_factory=list)

    def stale(self) -> bool:
        try:
            t = datetime.strptime(self.generated_at, "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=UTC
            )
        except ValueError:
            return True
        return (datetime.now(UTC) - t) > timedelta(hours=MAX_AGE_HOURS)


def _cache_path(student_id: int) -> Path:
    return _CACHE_DIR / f"student-{student_id}.json"


def _load_cache(student_id: int) -> TipCache | None:
    path = _cache_path(student_id)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        tips = [Tip(**t) for t in data.get("tips", [])]
        return TipCache(generated_at=data.get("generated_at", ""), tips=tips)
    except (json.JSONDecodeError, TypeError):
        return None


def _save_cache(student_id: int, cache: TipCache) -> None:
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"generated_at": cache.generated_at, "tips": [asdict(t) for t in cache.tips]}
    _cache_path(student_id).write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _load_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()


async def _mastered_concepts(student_id: int, limit: int = 6) -> list:
    concepts = await student.list_concepts()
    ranked = []
    for c in concepts:
        m = await student.get_mastery(student_id, c.id)
        score = m.score if m else 0.0
        if m and m.attempts > 0:
            ranked.append((score, c))
    ranked.sort(key=lambda pair: -pair[0])
    return [c for _, c in ranked[:limit]]


def _seed_curiosity() -> list[str]:
    """A few rotating themes for curiosity tips; keeps them fresh day to day."""
    return [
        "oceans and monsoons (Joshua is in Goa)",
        "space exploration and astronomy",
        "human body and health",
        "number patterns and geometry",
        "history of India — especially the last 200 years",
        "the Hindi language and its sister languages",
        "ancient civilizations",
        "how the internet and phones actually work",
        "climate and weather",
        "plants, animals, and ecosystems",
    ]


async def _generate_fresh(student_id: int, limit: int = DEFAULT_LIMIT) -> TipCache:
    mastered = await _mastered_concepts(student_id)
    themes = random.sample(_seed_curiosity(), k=min(4, len(_seed_curiosity())))

    sections: list[str] = []
    if mastered:
        sections.append("## Concepts Joshua has studied")
        for c in mastered:
            line = f"- {c.id}: {c.title}"
            if c.summary:
                line += f" — {c.summary}"
            sections.append(line)
    sections.append("\n## Curiosity themes (pick from these)")
    for t in themes:
        sections.append(f"- {t}")
    sections.append(
        "\n## Request\n"
        f"Produce {limit} tips total across the three flavors. "
        "Aim for roughly: 3 recap (if concepts above exist), 4 curiosity, 1 mnemonic. "
        "If no mastered concepts are listed, use all curiosity + mnemonic."
    )
    user = "\n".join(sections)

    system = persona.compose_system_prompt(task_hint=_load_prompt())
    data = ask_json(system, user, temperature=0.8, max_tokens=1500)

    tips_raw = data.get("tips", []) if isinstance(data, dict) else []
    tips: list[Tip] = []
    concept_id_by_title = {c.title.lower(): c.id for c in mastered}
    for t in tips_raw:
        if not isinstance(t, dict) or not t.get("body"):
            continue
        flavor = t.get("flavor", "curiosity")
        if flavor not in {"recap", "curiosity", "mnemonic"}:
            flavor = "curiosity"
        body = str(t["body"]).strip()
        if len(body) > 240:
            body = body[:237].rstrip() + "…"
        # match a concept by title if the tip references one we know
        concept_id = None
        for title_lc, cid in concept_id_by_title.items():
            if title_lc in body.lower():
                concept_id = cid
                break
        tips.append(
            Tip(
                flavor=flavor,
                title=(t.get("title") or "").strip()[:60] or flavor.capitalize(),
                body=body,
                tag=t.get("tag"),
                concept_id=concept_id,
            )
        )
    if not tips:
        tips = _fallback_tips()
    cache = TipCache(
        generated_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), tips=tips
    )
    _save_cache(student_id, cache)
    return cache


def _fallback_tips() -> list[Tip]:
    """Static fallback when the LLM is unreachable — keeps the carousel warm."""
    return [
        Tip(
            flavor="curiosity",
            title="Monsoon mathematics",
            body=(
                "Goa's monsoon drops about 3 metres of rain in four months. "
                "That's more than a giraffe is tall."
            ),
            tag="today",
        ),
        Tip(
            flavor="mnemonic",
            title="SOH-CAH-TOA",
            body="For right triangles: Sin=Opp/Hyp, Cos=Adj/Hyp, Tan=Opp/Adj.",
            tag="remember",
        ),
        Tip(
            flavor="curiosity",
            title="Speed of sound vs. light",
            body=(
                "Light reaches you a million times faster than sound — that's "
                "why lightning arrives before the thunderclap."
            ),
            tag="science",
        ),
        Tip(
            flavor="curiosity",
            title="Octopus hearts",
            body="An octopus has three hearts and blue-green blood. Two pump blood to the gills; one to the body.",
            tag="biology",
        ),
    ]


async def get_tips(
    student_id: int = student.DEFAULT_STUDENT_ID,
    *,
    limit: int = DEFAULT_LIMIT,
    force: bool = False,
) -> list[Tip]:
    cache = _load_cache(student_id)
    if cache and not force and not cache.stale() and cache.tips:
        return cache.tips[:limit]

    try:
        cache = await _generate_fresh(student_id, limit=limit)
    except Exception:  # noqa: BLE001 — tips are best-effort; fall through
        if cache and cache.tips:
            return cache.tips[:limit]
        return _fallback_tips()[:limit]
    return cache.tips[:limit]


async def prime_if_stale(student_id: int = student.DEFAULT_STUDENT_ID) -> None:
    """Fire-and-forget refresh; safe to schedule on app startup."""
    try:
        cache = _load_cache(student_id)
        if not cache or cache.stale():
            await _generate_fresh(student_id)
    except Exception:  # noqa: BLE001
        pass
