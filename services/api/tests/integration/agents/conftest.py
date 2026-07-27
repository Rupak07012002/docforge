import pytest
from sqlalchemy.orm import sessionmaker


@pytest.fixture()
def node_session_factory(engine):
    """A sessionmaker bound to the test engine, for AgentDeps.session_factory.
    Nodes open+close their own short-lived session per call (see
    app/agents/deps.py); those commits are immediately visible to the
    db_session fixture used for assertions since both point at the same
    Postgres instance."""
    return sessionmaker(bind=engine, future=True, expire_on_commit=False)
