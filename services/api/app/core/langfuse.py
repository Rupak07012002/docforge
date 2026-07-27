import logging
import os

import litellm
from langfuse import Langfuse

from app.core.config import settings

logger = logging.getLogger("docforge.langfuse")

# litellm's langfuse integration reads these from the process environment,
# not from our pydantic Settings object. `just` loads .env into the shell
# for local dev already; this is a safety net for any other entrypoint.
os.environ.setdefault("LANGFUSE_PUBLIC_KEY", settings.langfuse_public_key)
os.environ.setdefault("LANGFUSE_SECRET_KEY", settings.langfuse_secret_key)
os.environ.setdefault("LANGFUSE_HOST", settings.langfuse_host)

# Every litellm.completion()/litellm.embedding() call (agents, ingestion,
# retrieval) now automatically emits a Langfuse "generation" observation
# with model/tokens/cost/latency, nested under whatever @observe span is
# currently active (see app/agents/tracing.py's traced_node).
litellm.success_callback = ["langfuse"]
litellm.failure_callback = ["langfuse"]

langfuse_client = Langfuse(
    public_key=settings.langfuse_public_key,
    secret_key=settings.langfuse_secret_key,
    host=settings.langfuse_host,
)


def check_langfuse_connection() -> bool:
    ok = langfuse_client.auth_check()
    if ok:
        logger.info("Langfuse connection OK (host=%s)", settings.langfuse_host)
    else:
        logger.warning("Langfuse auth check failed (host=%s)", settings.langfuse_host)
    return ok
