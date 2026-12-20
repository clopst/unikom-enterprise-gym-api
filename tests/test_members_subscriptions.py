BUDI_SUBS = [
    {"subscription_id": 2, "plan_id": 1, "plan_name": "Bulanan Reguler", "price": 350000.0,
     "start_date": "2026-02-05", "end_date": "2026-03-05", "status": "Expired"},
    {"subscription_id": 3, "plan_id": 2, "plan_name": "Triwulan Hemat", "price": 950000.0,
     "start_date": "2026-03-06", "end_date": "2026-06-06", "status": "Active"},
]


def test_list_members_with_subscriptions(client):
    r = client.get("/members-subscriptions")
    data = r.json()["data"]
    assert r.status_code == 200
    assert r.json()["message"] == "Members with subscriptions retrieved"
    assert [m["member_id"] for m in data] == [1, 2, 3, 4]
    assert data[1]["subscriptions"] == BUDI_SUBS


def test_get_member_with_subscriptions(client):
    r = client.get("/members-subscriptions/2")
    assert r.status_code == 200
    assert r.json()["message"] == "Member with subscriptions found"
    assert r.json()["data"] == {
        "member_id": 2, "full_name": "Budi Santoso", "email": "budi.s@email.com",
        "phone": "085633334444", "join_date": "2026-02-05", "trainer_id": None,
        "subscriptions": BUDI_SUBS,
    }


def test_member_without_subscriptions_has_empty_list(client):
    client.post("/members", json={"full_name": "Eka Putri", "email": "eka.p@email.com"})
    assert client.get("/members-subscriptions/5").json()["data"]["subscriptions"] == []


def test_get_missing_member_with_subscriptions_returns_404(client):
    r = client.get("/members-subscriptions/99")
    assert r.status_code == 404
    assert r.json() == {"status": "error", "message": "Member 99 not found", "data": None}


def test_get_member_with_subscriptions_non_integer_id_returns_422(client):
    assert client.get("/members-subscriptions/abc").status_code == 422


def test_member_with_null_subscription_status(client, db_conn):
    # The schema permits NULL in subscriptions.status.
    db_conn.execute("UPDATE subscriptions SET status = NULL WHERE subscription_id = 1")
    r = client.get("/members-subscriptions/1")
    assert r.status_code == 200
    assert r.json()["data"]["subscriptions"][0]["status"] is None
