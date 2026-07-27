from __future__ import annotations

from typing import TypedDict


class UpdateState(TypedDict, total=False):
    stale_doc_id: str
    new_source_chunk_id: str
    stale_doc: dict
    new_source: dict
    sections: list[dict]
    original_doc_id: str
    critique: str
    doc_id: str
    eval_result: dict
    review_task_id: str
