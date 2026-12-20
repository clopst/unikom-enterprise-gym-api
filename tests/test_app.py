def test_test_database_has_sample_data(db_conn):
    assert db_conn.execute("SELECT count(*) AS n FROM members").fetchone()["n"] == 4


def test_unknown_route_returns_404_envelope(client):
    r = client.get("/does-not-exist")
    assert r.status_code == 404
    assert r.json() == {"status": "error", "message": "Not Found", "data": None}
