from __future__ import annotations

import operator
from typing import Annotated, TypedDict


class GenerateState(TypedDict, total=False):
    source_artifact_id: str
    topic: str
    target_path: str
    source_context: list[dict]
    outline: list[dict]
    sections: Annotated[list[dict], operator.add]
    critique: str
    doc_id: str
    eval_result: dict
    review_task_id: str
