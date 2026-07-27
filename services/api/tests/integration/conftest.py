import os
import pathlib
import subprocess
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

API_DIR = pathlib.Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = API_DIR / "migrations"
ALEMBIC_INI = API_DIR / "alembic.ini"

DEFAULT_TEST_DATABASE_URL = "postgresql+psycopg://docforge:docforge@localhost:5432/docforge_test"

INGESTION_TABLES = "webhook_event, review_task, citation_edge, doc_chunk, doc, source_artifact"


@pytest.fixture(scope="session")
def test_database_url() -> str:
    return os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)


@pytest.fixture(scope="session")
def _ensure_test_database(test_database_url: str) -> None:
    plain_url = test_database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    parsed = urlsplit(plain_url)
    db_name = parsed.path.lstrip("/")
    maintenance_url = urlunsplit(parsed._replace(path="/postgres"))

    try:
        conn = psycopg.connect(maintenance_url, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError as exc:
        pytest.skip(
            f"Postgres not reachable at {maintenance_url} "
            f"(start it with `just up` / `docker compose up -d postgres`): {exc}"
        )

    with conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,)).fetchone()
        if not exists:
            conn.execute(f'CREATE DATABASE "{db_name}"')
    conn.close()


@pytest.fixture(scope="session")
def alembic_config(test_database_url: str, _ensure_test_database: None) -> Config:
    cfg = Config(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    cfg.set_main_option("sqlalchemy.url", test_database_url)
    command.upgrade(cfg, "head")
    return cfg


@pytest.fixture(scope="session")
def engine(test_database_url: str, alembic_config: Config):
    eng = create_engine(test_database_url, future=True)
    yield eng
    eng.dispose()


@pytest.fixture()
def db_session(engine):
    session_factory = sessionmaker(bind=engine, future=True, expire_on_commit=False)
    session: Session = session_factory()
    session.execute(text(f"TRUNCATE TABLE {INGESTION_TABLES} RESTART IDENTITY CASCADE"))
    session.commit()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def fixture_repo(tmp_path: pathlib.Path) -> str:
    """A tiny local git repo, ingested the same way a real GitHub repo would
    be (via `git clone`), so tests don't depend on network access."""
    repo_dir = tmp_path / "fixture-repo"
    repo_dir.mkdir()
    (repo_dir / "app.py").write_text(
        "def add(a, b):\n"
        "    return a + b\n"
        "\n\n"
        "class Calculator:\n"
        "    def sub(self, a, b):\n"
        "        return a - b\n"
    )
    (repo_dir / "README.md").write_text("# Fixture Repo\n\n## Usage\n\nCall `add(1, 2)`.\n")

    def run(*args: str) -> None:
        subprocess.run(["git", *args], cwd=repo_dir, check=True, capture_output=True, text=True)

    run("init", "--quiet")
    run("config", "user.email", "test@docforge.local")
    run("config", "user.name", "docforge tests")
    run("add", "-A")
    run("commit", "--quiet", "-m", "initial commit")

    return f"file://{repo_dir}"
