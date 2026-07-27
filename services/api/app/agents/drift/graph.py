from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.agents.deps import AgentDeps
from app.agents.drift.nodes import build_nodes
from app.agents.drift.state import DriftState


def build_drift_graph(deps: AgentDeps | None = None, checkpointer: Any = None) -> CompiledStateGraph:
    deps = deps or AgentDeps()
    nodes = build_nodes(deps)

    builder = StateGraph(DriftState)
    builder.add_node("load_changed_source", nodes["load_changed_source"])
    builder.add_node("find_citing_docs", nodes["find_citing_docs"])
    builder.add_node("assess_drift", nodes["assess_drift"])
    builder.add_node("score", nodes["score"])
    builder.add_node("flag_or_pass", nodes["flag_or_pass"])

    builder.add_edge(START, "load_changed_source")
    builder.add_edge("load_changed_source", "find_citing_docs")
    builder.add_conditional_edges(
        "find_citing_docs", nodes["route_to_assessments"], ["assess_drift"]
    )
    builder.add_edge("assess_drift", "score")
    builder.add_edge("score", "flag_or_pass")
    builder.add_edge("flag_or_pass", END)

    return builder.compile(checkpointer=checkpointer)
