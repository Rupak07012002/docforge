from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.agents.deps import AgentDeps
from app.agents.update.nodes import build_nodes
from app.agents.update.state import UpdateState


def build_update_graph(deps: AgentDeps | None = None, checkpointer: Any = None) -> CompiledStateGraph:
    deps = deps or AgentDeps()
    nodes = build_nodes(deps)

    builder = StateGraph(UpdateState)
    builder.add_node("load_stale_doc_and_new_source", nodes["load_stale_doc_and_new_source"])
    builder.add_node("draft_reconciled_diff", nodes["draft_reconciled_diff"])
    builder.add_node("self_critique", nodes["self_critique"])
    builder.add_node("eval_gate", nodes["eval_gate"])
    builder.add_node("enqueue_review", nodes["enqueue_review"])

    builder.add_edge(START, "load_stale_doc_and_new_source")
    builder.add_edge("load_stale_doc_and_new_source", "draft_reconciled_diff")
    builder.add_edge("draft_reconciled_diff", "self_critique")
    builder.add_edge("self_critique", "eval_gate")
    builder.add_edge("eval_gate", "enqueue_review")
    builder.add_edge("enqueue_review", END)

    return builder.compile(checkpointer=checkpointer)
