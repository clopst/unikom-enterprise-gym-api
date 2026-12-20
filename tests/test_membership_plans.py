PLAN_1 = {
    "plan_id": 1,
    "plan_name": "Bulanan Reguler",
    "duration_months": 1,
    "price": 350000.0,
    "description": "Akses penuh alat gym selama 1 bulan",
}


def test_list_membership_plans(client):
    r = client.get("/membership-plans")
    body = r.json()
    assert r.status_code == 200
    assert body["status"] == "success"
    assert body["message"] == "Membership plans retrieved"
    assert len(body["data"]) == 3
    assert body["data"][0] == PLAN_1
    assert isinstance(body["data"][0]["price"], float)


def test_get_membership_plan_by_id(client):
    r = client.get("/membership-plans/3")
    assert r.status_code == 200
    assert r.json()["message"] == "Membership plan found"
    assert r.json()["data"]["plan_name"] == "Tahunan VIP"
    assert r.json()["data"]["price"] == 3200000.0


def test_get_missing_membership_plan_returns_404(client):
    r = client.get("/membership-plans/99")
    assert r.status_code == 404
    assert r.json() == {"status": "error", "message": "Membership plan 99 not found", "data": None}


def test_get_membership_plan_with_non_integer_id_returns_422(client):
    r = client.get("/membership-plans/abc")
    assert r.status_code == 422
    assert r.json()["status"] == "error"
    assert r.json()["data"] is None
    assert "plan_id" in r.json()["message"]
