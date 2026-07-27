from __future__ import annotations

import operator
from typing import Annotated, TypedDict


class DriftState(TypedDict, total=False):
    changed_chunk_id: str
    changed_chunk: dict
    citing_chunks: list[dict]
    results: Annotated[list[dict], operator.add]
