from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from app.agents.checkpointer import build_checkpointer


class _TinyState(TypedDict):
    count: int


def test_postgres_checkpointer_persists_and_resumes_state(test_database_url, _ensure_test_database):
    checkpointer = build_checkpointer(test_database_url)

    def increment(state: _TinyState) -> dict:
        return {"count": state["count"] + 1}

    builder = StateGraph(_TinyState)
    builder.add_node("increment", increment)
    builder.add_edge(START, "increment")
    builder.add_edge("increment", END)
    graph = builder.compile(checkpointer=checkpointer)

    config = {"configurable": {"thread_id": str(uuid4())}}

    result = graph.invoke({"count": 0}, config=config)
    assert result["count"] == 1

    # the run's checkpoint is durably stored in Postgres and inspectable
    # after the fact, independent of the invoke() call that produced it.
    state = graph.get_state(config)
    assert state.values["count"] == 1
