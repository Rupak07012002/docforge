"""promptfoo python providers wrapping docforge's actual agent prompts, so
CI catches prompt-shape regressions (e.g. an edit that breaks JSON output)
fast, before the full Langfuse-dataset eval (app/evaluation/agent_eval.py)
runs against ~150 labeled examples. See drift.yaml / judge.yaml.

Requires LITELLM_API_BASE / LITELLM_API_KEY (and the provider's own
upstream keys, configured on the LiteLLM proxy side) to be set - these
smoke tests make real model calls through the proxy, same as production.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Defensive: make `app.*` importable regardless of the CWD promptfoo
# happens to invoke this script's subprocess from.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.drift.classifier import classify_drift  # noqa: E402
from app.agents.eval_gate import run_llm_judge  # noqa: E402
from app.core.llm import LLMClient  # noqa: E402

_llm_client = LLMClient()


def call_classify_drift(prompt: str, options: dict, context: dict) -> dict:
    variables = context["vars"]
    result = classify_drift(
        _llm_client,
        source_content=variables["source_content"],
        doc_content=variables["doc_content"],
        doc_path=variables.get("doc_path", "unknown"),
    )
    return {"output": json.dumps(result)}


def call_judge(prompt: str, options: dict, context: dict) -> dict:
    variables = context["vars"]
    judge = run_llm_judge(
        _llm_client,
        doc_content=variables["doc_content"],
        source_context=[
            {"chunk_id": "chunk-1", "doc_path": "source", "content": variables["source_content"]}
        ],
    )
    return {"output": json.dumps(judge.model_dump())}
