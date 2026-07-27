from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.agents.deps import AgentDeps
from app.agents.generate.nodes import build_nodes
from app.agents.generate.state import GenerateState


def build_generate_graph(deps: AgentDeps | None = None, checkpointer: Any = None) -> CompiledStateGraph:
    deps = deps or AgentDeps()
    nodes = build_nodes(deps)

    builder = StateGraph(GenerateState)
    builder.add_node("fetch_source", nodes["fetch_source"])
    builder.add_node("plan_outline", nodes["plan_outline"])
    builder.add_node("draft_one_section", nodes["draft_one_section"])
    builder.add_node("self_critique", nodes["self_critique"])
    builder.add_node("attach_citations", nodes["attach_citations"])
    builder.add_node("eval_gate", nodes["eval_gate"])
    builder.add_node("enqueue_review", nodes["enqueue_review"])

    builder.add_edge(START, "fetch_source")
    builder.add_edge("fetch_source", "plan_outline")
    builder.add_conditional_edges("plan_outline", nodes["route_to_sections"], ["draft_one_section"])
    builder.add_edge("draft_one_section", "self_critique")
    builder.add_edge("self_critique", "attach_citations")
    builder.add_edge("attach_citations", "eval_gate")
    builder.add_edge("eval_gate", "enqueue_review")
    builder.add_edge("enqueue_review", END)

    return builder.compile(checkpointer=checkpointer)
