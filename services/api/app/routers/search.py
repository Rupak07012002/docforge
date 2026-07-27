import json
from collections.abc import Iterator
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from langfuse.decorators import langfuse_context, observe
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.llm import LLMClient
from app.db.session import get_session
from app.retrieval.schemas import SearchFilters, SearchResult
from app.retrieval.search import hybrid_search

router = APIRouter()

SEARCH_ANSWER_SYSTEM_PROMPT = """You are a helpful assistant answering questions about a codebase using
the provided source material. Answer concisely and only state things the source material supports. If the
source material doesn't answer the question, say so."""


class SearchRequest(BaseModel):
    query: str
    limit: int = 10
    source_artifact_id: UUID | None = None
    doc_type: str | None = None
    language: str | None = None
    chunk_type: str | None = None
    path_prefix: str | None = None


class CitationResponse(BaseModel):
    source_uri: str
    doc_path: str
    symbol_name: str | None
    start_line: int | None
    end_line: int | None
    locator: str


class SearchResultResponse(BaseModel):
    chunk_id: UUID
    doc_id: UUID
    content: str
    chunk_type: str
    symbol_name: str | None
    score: float
    semantic_rank: int | None
    fulltext_rank: int | None
    citation: CitationResponse


class SearchResponse(BaseModel):
    results: list[SearchResultResponse]


def _to_response(result: SearchResult) -> SearchResultResponse:
    return SearchResultResponse(
        chunk_id=result.chunk_id,
        doc_id=result.doc_id,
        content=result.content,
        chunk_type=result.chunk_type,
        symbol_name=result.symbol_name,
        score=result.score,
        semantic_rank=result.semantic_rank,
        fulltext_rank=result.fulltext_rank,
        citation=CitationResponse(
            source_uri=result.citation.source_uri,
            doc_path=result.citation.doc_path,
            symbol_name=result.citation.symbol_name,
            start_line=result.citation.start_line,
            end_line=result.citation.end_line,
            locator=result.citation.locator,
        ),
    )


@router.post("/search")
@observe(name="hybrid-search")
def search(request: SearchRequest, session: Session = Depends(get_session)) -> SearchResponse:
    langfuse_context.update_current_observation(
        input={"query": request.query, "limit": request.limit}
    )

    filters = SearchFilters(
        source_artifact_id=request.source_artifact_id,
        doc_type=request.doc_type,
        language=request.language,
        chunk_type=request.chunk_type,
        path_prefix=request.path_prefix,
    )
    results = hybrid_search(session, query_text=request.query, filters=filters, limit=request.limit)
    response = SearchResponse(results=[_to_response(r) for r in results])

    langfuse_context.update_current_observation(output={"result_count": len(response.results)})
    return response


def _sse_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.get("/search/stream")
def search_stream(
    query: str = Query(...),
    limit: int = Query(10),
    source_artifact_id: UUID | None = Query(None),
    doc_type: str | None = Query(None),
    language: str | None = Query(None),
    chunk_type: str | None = Query(None),
    path_prefix: str | None = Query(None),
    session: Session = Depends(get_session),
) -> StreamingResponse:
    """Server-Sent Events: a `citations` event with the retrieved sources,
    then a `token` event per answer chunk as the model streams, then
    `done` (or `error` if the model call fails partway through)."""
    filters = SearchFilters(
        source_artifact_id=source_artifact_id,
        doc_type=doc_type,
        language=language,
        chunk_type=chunk_type,
        path_prefix=path_prefix,
    )
    results = hybrid_search(session, query_text=query, filters=filters, limit=limit)
    citation_payload = [_to_response(r).model_dump(mode="json") for r in results]

    @observe(name="search-stream")
    def event_stream() -> Iterator[str]:
        langfuse_context.update_current_observation(input={"query": query, "limit": limit})
        yield _sse_event("citations", {"results": citation_payload})

        if not results:
            yield _sse_event("token", {"text": "I couldn't find anything relevant in the indexed docs."})
            yield _sse_event("done", {})
            return

        context = "\n\n".join(f"[{r.citation.doc_path}] {r.content}" for r in results)
        messages = [
            {"role": "system", "content": SEARCH_ANSWER_SYSTEM_PROMPT},
            {"role": "user", "content": f"SOURCE MATERIAL:\n{context}\n\nQUESTION:\n{query}"},
        ]

        llm_client = LLMClient()
        try:
            for delta in llm_client.stream_complete("draft", messages):
                yield _sse_event("token", {"text": delta})
        except Exception as exc:  # noqa: BLE001 - surface any provider/proxy error to the client
            yield _sse_event("error", {"message": str(exc)})
            return

        yield _sse_event("done", {})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
