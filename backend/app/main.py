from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.config import settings
from backend.app.routers import catalog as catalog_router
from backend.app.routers import chat as chat_router
from backend.app.routers import health as health_router
from backend.app.routers import pdf as pdf_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    print(
        f"[josh-tutor] model={settings.LLM_MODEL!r} "
        f"base={settings.LLM_BASE_URL!r} frontend={settings.FRONTEND_URL!r}"
    )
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
