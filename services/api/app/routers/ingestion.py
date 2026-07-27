from fastapi import APIRouter
from pydantic import BaseModel

from app.worker.tasks import ingest_github_repo_task

router = APIRouter()


class IngestGithubRequest(BaseModel):
    repo_url: str
    ref: str = "HEAD"


class IngestGithubResponse(BaseModel):
    celery_task_id: str


@router.post("/ingest/github", status_code=202)
def ingest_github(request: IngestGithubRequest) -> IngestGithubResponse:
    async_result = ingest_github_repo_task.delay(repo_url=request.repo_url, ref=request.ref)
    return IngestGithubResponse(celery_task_id=async_result.id)
