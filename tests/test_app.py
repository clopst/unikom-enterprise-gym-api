def test_test_database_has_sample_data(db_conn):
    assert db_conn.execute("SELECT count(*) AS n FROM members").fetchone()["n"] == 4


def test_unknown_route_returns_404_envelope(client):
    r = client.get("/does-not-exist")
    assert r.status_code == 404
    assert r.json() == {"status": "error", "message": "Not Found", "data": None}


def test_startup_with_wrong_password_fails_fast_with_clear_error():
    import time

    import psycopg
    import pytest
    from fastapi.testclient import TestClient

    from app.main import create_app

    bad_url = "postgresql://postgres:wrong-password@localhost:5432/debug_body_gym_test"
    start = time.monotonic()
    with pytest.raises(psycopg.OperationalError, match="password authentication failed"):
        with TestClient(create_app(bad_url)):
            pass
    assert time.monotonic() - start < 10
