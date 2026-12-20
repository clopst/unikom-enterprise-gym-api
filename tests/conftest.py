import os
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

from app.main import create_app

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/debug_body_gym_test",
)
SQL_FILE = Path(__file__).resolve().parent.parent / "debug_body_gym.sql"


@pytest.fixture(scope="session", autouse=True)
def test_database():
    """Create the test database if it does not exist."""
    admin_url = make_conninfo(TEST_DATABASE_URL, dbname="postgres")
    test_db = psycopg.conninfo.conninfo_to_dict(TEST_DATABASE_URL)["dbname"]
    with psycopg.connect(admin_url, autocommit=True) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (test_db,)
        ).fetchone()
        if not exists:
            conn.execute(psycopg.sql.SQL("CREATE DATABASE {}").format(psycopg.sql.Identifier(test_db)))


def reset_database() -> None:
    """Remove all tables, then load the sample data again."""
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
        conn.execute(SQL_FILE.read_text())


@pytest.fixture
def client():
    reset_database()
    with TestClient(create_app(TEST_DATABASE_URL)) as c:
        yield c


@pytest.fixture
def db_conn(client):
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True, row_factory=dict_row) as conn:
        yield conn
