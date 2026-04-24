import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.config import settings
from backend.app.services import tips as tips_service
from backend.app.routers import catalog as catalog_router
from backend.app.routers import chat as chat_router
from backend.app.routers import check as check_router
from backend.app.routers import concept as concept_router
from backend.app.routers import curiosity as curiosity_router
from backend.app.routers import diagnostic as diagnostic_router
from backend.app.routers import health as health_router
from backend.app.routers import lesson as lesson_router
from backend.app.routers import log as log_router
from backend.app.routers import mastery as mastery_router
from backend.app.routers import models as models_router
from backend.app.routers import pdf as pdf_router
from backend.app.routers import student as student_router
from backend.app.routers import syllabus as syllabus_router
from backend.app.routers import teach as teach_router
from backend.app.routers import tips as tips_router
from backend.app.routers import voice as voice_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    print(
        f"[josh-tutor] model={settings.LLM_MODEL!r} "
        f"base={settings.LLM_BASE_URL!r} frontend={settings.FRONTEND_URL!r}"
    )
    # Apply any saved per-student model preference before serving traffic.
    await models_router.hydrate_from_preferences()
    # Warm the tip cache in the background so the first wait feels instant.
    asyncio.create_task(tips_service.prime_if_stale())
    yield


app = FastAPI(title="josh-tutor", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_origin_regex=r"^https?://[a-zA-Z0-9-]+\.ts\.net(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router.router)
app.include_router(chat_router.router, prefix="/api")
app.include_router(pdf_router.router, prefix="/api")
app.include_router(catalog_router.router, prefix="/api")
app.include_router(check_router.router, prefix="/api")
app.include_router(concept_router.router, prefix="/api")
app.include_router(curiosity_router.router, prefix="/api")
app.include_router(lesson_router.router, prefix="/api")
app.include_router(log_router.router, prefix="/api")
app.include_router(mastery_router.router, prefix="/api")
app.include_router(models_router.router, prefix="/api")
app.include_router(student_router.router, prefix="/api")
app.include_router(syllabus_router.router, prefix="/api")
app.include_router(teach_router.router, prefix="/api")
app.include_router(diagnostic_router.router, prefix="/api")
app.include_router(tips_router.router, prefix="/api")
app.include_router(voice_router.router, prefix="/api")
