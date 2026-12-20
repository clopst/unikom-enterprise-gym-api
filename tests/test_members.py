ANDI = {
    "member_id": 1,
    "full_name": "Andi Wijaya",
    "email": "andi.w@email.com",
    "phone": "085611112222",
    "join_date": "2026-01-10",
    "trainer_id": 1,
}
NEW = {"full_name": "Eka Putri", "email": "eka.p@email.com", "phone": "085699990000", "trainer_id": 2}


def test_list_members(client):
    r = client.get("/members")
    assert r.status_code == 200
    assert r.json()["message"] == "Members retrieved"
    assert len(r.json()["data"]) == 4
    assert r.json()["data"][0] == ANDI


def test_get_member_by_id(client):
    r = client.get("/members/2")
    assert r.status_code == 200
    assert r.json()["message"] == "Member found"
    assert r.json()["data"]["trainer_id"] is None


def test_get_missing_member_returns_404(client):
    r = client.get("/members/99")
    assert r.status_code == 404
    assert r.json() == {"status": "error", "message": "Member 99 not found", "data": None}


def test_get_member_with_non_integer_id_returns_422(client):
    r = client.get("/members/abc")
    assert r.status_code == 422
    assert "member_id" in r.json()["message"]


def test_get_member_with_id_above_int_range_returns_422(client):
    assert client.get("/members/2147483648").status_code == 422


def test_create_member(client, db_conn):
    # Use the database date. The container clock can be in a different time zone.
    today = db_conn.execute("SELECT CURRENT_DATE AS d").fetchone()["d"].isoformat()
    r = client.post("/members", json=NEW)
    assert r.status_code == 201
    assert r.headers["location"] == "/members/5"
    assert r.json()["message"] == "Member created"
    assert r.json()["data"] == {**NEW, "member_id": 5, "join_date": today}


def test_create_member_stores_email_in_lowercase(client):
    r = client.post("/members", json={**NEW, "email": "Eka.P@Email.com"})
    assert r.json()["data"]["email"] == "eka.p@email.com"


def test_create_member_with_duplicate_email_returns_409(client):
    r = client.post("/members", json={**NEW, "email": "andi.w@email.com"})
    assert r.status_code == 409
    assert r.json() == {"status": "error", "message": "Email andi.w@email.com already exists", "data": None}


def test_create_member_with_duplicate_email_in_other_case_returns_409(client):
    assert client.post("/members", json={**NEW, "email": "ANDI.W@email.com"}).status_code == 409


def test_create_member_with_unknown_trainer_returns_422(client):
    r = client.post("/members", json={**NEW, "trainer_id": 99})
    assert r.status_code == 422
    assert r.json()["message"] == "Trainer 99 not found"


def test_create_member_with_invalid_email_returns_422(client):
    r = client.post("/members", json={**NEW, "email": "not-an-email"})
    assert r.status_code == 422
    assert "email" in r.json()["message"]


def test_create_member_with_blank_name_returns_422(client):
    assert client.post("/members", json={**NEW, "full_name": "   "}).status_code == 422


def test_create_member_with_unknown_field_returns_422(client):
    r = client.post("/members", json={**NEW, "member_id": 10})
    assert r.status_code == 422
    assert "member_id" in r.json()["message"]


def test_create_member_with_malformed_json_returns_422(client):
    r = client.post("/members", content='{"full_name":', headers={"Content-Type": "application/json"})
    assert r.status_code == 422
    assert r.json()["status"] == "error"


def test_unsupported_method_returns_405_envelope(client):
    r = client.patch("/members/1")
    assert r.status_code == 405
    assert r.json() == {"status": "error", "message": "Method Not Allowed", "data": None}


BUDI_PUT = {"full_name": "Budi S.", "email": "budi.s@email.com", "join_date": "2026-02-05", "trainer_id": 3}


def test_update_member_replaces_record(client):
    r = client.put("/members/2", json=BUDI_PUT)
    assert r.status_code == 200
    assert r.json()["message"] == "Member updated"
    assert r.json()["data"] == {**BUDI_PUT, "member_id": 2, "phone": None}


def test_update_member_can_remove_trainer(client):
    body = {**ANDI, "trainer_id": None}
    del body["member_id"]
    assert client.put("/members/1", json=body).json()["data"]["trainer_id"] is None


def test_update_missing_member_returns_404(client):
    r = client.put("/members/99", json=BUDI_PUT)
    assert r.status_code == 404
    assert r.json()["message"] == "Member 99 not found"


def test_update_member_without_join_date_returns_422(client):
    body = {k: v for k, v in BUDI_PUT.items() if k != "join_date"}
    r = client.put("/members/2", json=body)
    assert r.status_code == 422
    assert "join_date" in r.json()["message"]


def test_update_member_to_existing_email_returns_409(client):
    r = client.put("/members/2", json={**BUDI_PUT, "email": "andi.w@email.com"})
    assert r.status_code == 409
    assert r.json()["message"] == "Email andi.w@email.com already exists"


def test_update_member_with_unknown_trainer_returns_422(client):
    r = client.put("/members/2", json={**BUDI_PUT, "trainer_id": 99})
    assert r.status_code == 422
    assert r.json()["message"] == "Trainer 99 not found"


def test_delete_member_returns_204_and_cascades(client, db_conn):
    r = client.delete("/members/2")
    assert r.status_code == 204
    assert r.content == b""
    assert client.get("/members/2").status_code == 404
    assert db_conn.execute("SELECT count(*) AS n FROM subscriptions WHERE member_id = 2").fetchone()["n"] == 0
    assert db_conn.execute("SELECT count(*) AS n FROM attendance WHERE member_id = 2").fetchone()["n"] == 0


def test_delete_missing_member_returns_404(client):
    r = client.delete("/members/99")
    assert r.status_code == 404
    assert r.json()["message"] == "Member 99 not found"


def test_list_members_with_null_join_date(client, db_conn):
    # The schema permits NULL in join_date. A row added outside the API can have it.
    db_conn.execute("INSERT INTO members (full_name, email, join_date) VALUES ('Fajar', 'fajar@email.com', NULL)")
    r = client.get("/members")
    assert r.status_code == 200
    assert r.json()["data"][-1]["join_date"] is None


def test_unsupported_method_response_has_allow_header(client):
    r = client.patch("/members/1")
    assert set(r.headers["allow"].replace(" ", "").split(",")) == {"GET", "PUT", "DELETE"}
