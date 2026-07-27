from fastapi import APIRouter
from langfuse.decorators import langfuse_context, observe

router = APIRouter()


@router.get("/hello")
@observe(name="hello-world")
def hello() -> dict[str, str]:
    langfuse_context.update_current_observation(
        metadata={"greeting": "hello"},
    )
    return {"message": "Hello from docforge API"}
