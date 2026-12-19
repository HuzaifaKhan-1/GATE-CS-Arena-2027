from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import (
    analytics,
    auth,
    importer,
    lectures,
    mistakes,
    mocks,
    pyqs,
    syllabus,
    tests,
)
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine, ensure_schema_migrations
from app.services.seed_data import seed_initial_data

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations()
    Path(settings.MEDIA_DIR).mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Path(settings.MEDIA_DIR).mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.MEDIA_DIR), name="media")

api_prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=api_prefix)
app.include_router(syllabus.router, prefix=api_prefix)
app.include_router(lectures.router, prefix=api_prefix)
app.include_router(pyqs.router, prefix=api_prefix)
app.include_router(tests.router, prefix=api_prefix)
app.include_router(mocks.router, prefix=api_prefix)
app.include_router(mistakes.router, prefix=api_prefix)
app.include_router(analytics.router, prefix=api_prefix)
app.include_router(importer.router, prefix=api_prefix)


@app.get("/health")
def health_check():
    return {"status": "ok", "app": settings.APP_NAME}
