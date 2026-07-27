import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.langfuse import check_langfuse_connection, langfuse_client
from app.routers import docs, hello, ingestion, review_tasks, search, webhooks

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    check_langfuse_connection()
    yield
    langfuse_client.flush()


app = FastAPI(title="docforge API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(hello.router, prefix="/api", tags=["hello"])
app.include_router(ingestion.router, prefix="/api", tags=["ingestion"])
app.include_router(search.router, prefix="/api", tags=["search"])
app.include_router(docs.router, prefix="/api", tags=["docs"])
app.include_router(review_tasks.router, prefix="/api", tags=["review-tasks"])
app.include_router(webhooks.router, prefix="/api", tags=["webhooks"])


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
