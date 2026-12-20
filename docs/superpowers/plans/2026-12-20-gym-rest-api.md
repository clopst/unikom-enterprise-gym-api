# Gym REST API Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a FastAPI REST API for the gym database, with CRUD on `members`, read endpoints on `membership_plans`, and members with their subscriptions.

**Architecture:** One FastAPI app with three routers. Each router holds its Pydantic schemas and its hand-written SQL. A `psycopg_pool` connection pool opens in the app lifespan. All responses go through one envelope helper, and all errors go through central exception handlers.

**Tech Stack:** Python, FastAPI, psycopg 3, psycopg_pool, pydantic-settings, email-validator, pytest, httpx, uv (development only), PostgreSQL.

**Spec:** `docs/superpowers/specs/2026-12-20-gym-rest-api-design.md`

## Global Constraints

- Work on the branch `feat/gym-rest-api`, not on `main`.
- Do not change `debug_body_gym.sql`.
- Do not use an ORM. Write all SQL by hand. Pass all values as psycopg parameters (`%s` or `%(name)s`). Do not build SQL with f-strings or `+`.
- Each response with a body uses the envelope `{"status": ..., "message": ..., "data": ...}`.
- `status` is `"success"` or `"error"`. On an error, `data` is `null`.
- `DELETE` returns 204 with no body.
- All messages are in English. Paths have no `/api/` prefix.
- Dates are ISO 8601 (`YYYY-MM-DD`). `price` is a JSON number.
- The default database URL is `postgresql://postgres:postgres@localhost:5432/debug_body_gym`. The API reads `DATABASE_URL` from the environment or from `.env`.
- Tests use the database `debug_body_gym_test`. Tests never connect to `debug_body_gym`.
- `requires-python = ">=3.10"`. For development, pin Python 3.13 with `uv python pin 3.13`.
- If the dependencies change, run `uv export --no-dev --no-hashes --no-emit-project -o requirements.txt` and commit the result.
- Write code comments and commit messages in Simplified Technical English (short sentences, active voice, no semicolons).

## Review Focus

1. A path key that is not an integer (`/members/abc`) or is above the PostgreSQL `INT` range (`/members/2147483648`) must give a 422 envelope, not a 500. Tests in Tasks 2 and 3.
2. A request body that is not valid JSON must give a 422 envelope. Test in Task 3.
3. A body with an unknown field, for example `member_id` in a `POST`, must give a 422 that names the field. Test in Task 3.
4. An email that differs from an existing email only in letter case (`ANDI.W@email.com`) must give 409. The API stores emails in lowercase. Test in Task 3.
5. A `full_name` with only spaces must give 422. Test in Task 3.

---

### Task 1: Project setup, app factory, envelope and error handlers

**Files:**
- Create: `pyproject.toml`, `uv.lock`, `.python-version`, `requirements.txt`, `.gitignore`, `.env.example`, `docker-compose.yml`
- Create: `app/__init__.py`, `app/config.py`, `app/db.py`, `app/responses.py`, `app/errors.py`, `app/main.py`
- Create: `tests/__init__.py`, `tests/conftest.py`, `tests/test_app.py`
- Commit also: `debug_body_gym.sql`, `docs/superpowers/specs/2026-12-20-gym-rest-api-design.md`, this plan

**Interfaces:**
- Produces:
  - `app.config.Settings` (pydantic-settings, `env_file=".env"`), field `database_url: str` with the default URL from Global Constraints. `app.config.get_settings() -> Settings`.
  - `app.db.MAX_PG_INT = 2_147_483_647`
  - `app.db.get_conn(request: Request) -> Iterator[psycopg.Connection]`: a FastAPI dependency. It takes a connection from `request.app.state.pool`. Rows are dicts (`dict_row`).
  - `app.responses.success(data: Any, message: str, status_code: int = 200, headers: dict[str, str] | None = None) -> JSONResponse`
  - `app.responses.error(message: str, status_code: int) -> JSONResponse`
  - `app.errors.ApiError(status_code: int, message: str)`: an `Exception` subclass.
  - `app.errors.register_error_handlers(app: FastAPI) -> None`
  - `app.main.create_app(database_url: str | None = None) -> FastAPI`, and the module variable `app = create_app()`.
  - Test fixtures in `tests/conftest.py`: `client` (a `TestClient` on a fresh test database) and `db_conn` (a psycopg connection to the test database, autocommit).

- [ ] **Step 1: Create the branch and the uv project**

```bash
git switch -c feat/gym-rest-api
uv init --app --no-readme --vcs none .
uv python pin 3.13
uv add fastapi uvicorn "psycopg[binary]" psycopg-pool pydantic-settings email-validator
uv add --dev pytest httpx
```

Remove the `main.py` that `uv init` makes. Set `requires-python = ">=3.10"` in `pyproject.toml`. Add `[tool.pytest.ini_options]` with `pythonpath = ["."]` and `testpaths = ["tests"]`.

- [ ] **Step 2: Create the support files**

- `.gitignore`: `.venv/`, `.env`, `__pycache__/`, `.pytest_cache/`.
- `.env.example`: `DATABASE_URL=postgresql://postgres:postgres@localhost:5432/debug_body_gym`
- `docker-compose.yml`: service `db`, image `postgres:17`, `POSTGRES_USER=postgres`, `POSTGRES_PASSWORD=postgres`, `POSTGRES_DB=debug_body_gym`, port `5432:5432`, mount `./debug_body_gym.sql` to `/docker-entrypoint-initdb.d/01-debug_body_gym.sql:ro`, one named volume for the data.

- [ ] **Step 3: Start PostgreSQL for development**

Run: `docker compose up -d && docker compose exec db psql -U postgres -d debug_body_gym -c "SELECT count(*) FROM members"`
Expected: `4`

- [ ] **Step 4: Write `tests/conftest.py`**

- `TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/debug_body_gym_test")`
- Session fixture: connect to the `postgres` database with the same credentials (`psycopg.conninfo.make_conninfo(TEST_DATABASE_URL, dbname="postgres")`, autocommit). If `debug_body_gym_test` is not in `pg_database`, create it.
- Function helper `reset_database()`: connect to the test database with autocommit. Run `DROP SCHEMA public CASCADE` and `CREATE SCHEMA public`. Then run the full text of `debug_body_gym.sql`.
- Fixture `client`: call `reset_database()`, then `with TestClient(create_app(TEST_DATABASE_URL)) as c: yield c`.
- Fixture `db_conn`: yield an autocommit connection to the test database with `row_factory=dict_row`. It depends on `client`, so the data is fresh.

- [ ] **Step 5: Write the failing tests in `tests/test_app.py`**

```python
def test_test_database_has_sample_data(db_conn):
    assert db_conn.execute("SELECT count(*) AS n FROM members").fetchone()["n"] == 4

def test_unknown_route_returns_404_envelope(client):
    r = client.get("/does-not-exist")
    assert r.status_code == 404
    assert r.json() == {"status": "error", "message": "Not Found", "data": None}
```

- [ ] **Step 6: Run the tests to verify they fail**

Run: `uv run pytest tests/test_app.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.main'`

- [ ] **Step 7: Implement the `app` package**

- `create_app` opens `ConnectionPool(url, kwargs={"row_factory": dict_row}, open=False)` in the lifespan, calls `pool.open()`, stores it on `app.state.pool`, and closes it at shutdown. If `database_url` is `None`, use `get_settings().database_url`.
- `success` and `error` build `{"status", "message", "data"}` and pass it through `jsonable_encoder`. `error` sets `data` to `None`.
- `register_error_handlers` adds these handlers:
  - `ApiError`: `error(exc.message, exc.status_code)`.
  - `StarletteHTTPException`: `error(str(exc.detail), exc.status_code)`.
  - `RequestValidationError`: status 422. The message is `"Invalid request: "` plus the errors joined with `", "`. Each error is `f"{field}: {msg}"`. `field` is `".".join(str(p) for p in loc[1:])`, or `str(loc[0])` if that is empty.
  - `Exception`: `error("Internal server error", 500)`.

- [ ] **Step 8: Run the tests to verify they pass**

Run: `uv run pytest tests/test_app.py -v`
Expected: 2 passed

- [ ] **Step 9: Export `requirements.txt` and commit**

```bash
uv export --no-dev --no-hashes --no-emit-project -o requirements.txt
git add .
git commit -m "feat: add project setup, response envelope and error handlers"
```

Before the commit, make sure `git status` does not show `.env` or `.venv`.

---

### Task 2: Membership plans read endpoints (goal 2)

**Files:**
- Create: `app/membership_plans.py`
- Modify: `app/main.py` (include the router)
- Test: `tests/test_membership_plans.py`

**Interfaces:**
- Consumes: `get_conn`, `MAX_PG_INT`, `success`, `ApiError` from Task 1.
- Produces: `app.membership_plans.router` (`APIRouter(prefix="/membership-plans")`). The schema `MembershipPlan` has `plan_id: int`, `plan_name: str`, `duration_months: int`, `price: float`, `description: str | None`.

- [ ] **Step 1: Write the failing tests**

```python
PLAN_1 = {"plan_id": 1, "plan_name": "Bulanan Reguler", "duration_months": 1,
          "price": 350000.0, "description": "Akses penuh alat gym selama 1 bulan"}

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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_membership_plans.py -v`
Expected: FAIL. The status code is 404 because the route does not exist.

- [ ] **Step 3: Implement the router**

- `GET ""`: select all rows `ORDER BY plan_id`. Message `"Membership plans retrieved"`.
- `GET "/{plan_id}"`: `plan_id: Annotated[int, Path(ge=1, le=MAX_PG_INT)]`. Message `"Membership plan found"`. If no row, raise `ApiError(404, f"Membership plan {plan_id} not found")`.
- Validate each row with `MembershipPlan` before you return it. This changes `Decimal` to `float`.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest -v`
Expected: all passed

- [ ] **Step 5: Commit**

```bash
git add app tests
git commit -m "feat: add membership plans read endpoints"
```

---

### Task 3: Members list, get and create (goal 1, part 1)

**Files:**
- Create: `app/members.py`
- Modify: `app/main.py` (include the router)
- Test: `tests/test_members.py`

**Interfaces:**
- Consumes: `get_conn`, `MAX_PG_INT`, `success`, `ApiError` from Task 1.
- Produces:
  - `app.members.router` (`APIRouter(prefix="/members")`).
  - `Member`: `member_id: int`, `full_name: str`, `email: str`, `phone: str | None`, `join_date: date`, `trainer_id: int | None`.
  - `MemberIn` (base, `model_config = ConfigDict(extra="forbid")`): `full_name` (stripped, 1 to 100 characters), `email: EmailStr` (100 characters or fewer, changed to lowercase by a validator), `phone: str | None = None` (20 characters or fewer), `trainer_id: int | None = Field(None, ge=1, le=MAX_PG_INT)`.
  - `MemberCreate(MemberIn)`: `join_date: date | None = None`.
  - `MemberUpdate(MemberIn)`: `join_date: date` (required). Task 4 uses it.
  - `MemberId = Annotated[int, Path(ge=1, le=MAX_PG_INT)]`. Tasks 4 and 5 use it.

- [ ] **Step 1: Write the failing tests**

```python
ANDI = {"member_id": 1, "full_name": "Andi Wijaya", "email": "andi.w@email.com",
        "phone": "085611112222", "join_date": "2026-01-10", "trainer_id": 1}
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_members.py -v`
Expected: FAIL. The status codes are 404 because the routes do not exist.

- [ ] **Step 3: Implement the router**

- `GET ""`: select all members `ORDER BY member_id`. Message `"Members retrieved"`.
- `GET "/{member_id}"`: message `"Member found"`. If no row, raise `ApiError(404, f"Member {member_id} not found")`.
- `POST ""` with status 201: `INSERT ... VALUES (..., COALESCE(%(join_date)s, CURRENT_DATE), ...) RETURNING *`. Message `"Member created"`. Header `Location: /members/{member_id}`.
- Run the `INSERT` inside `with conn.transaction():`. Catch the psycopg errors outside that block:
  - `psycopg.errors.UniqueViolation`: `ApiError(409, f"Email {email} already exists")`.
  - `psycopg.errors.ForeignKeyViolation`: `ApiError(422, f"Trainer {trainer_id} not found")`.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest -v`
Expected: all passed

- [ ] **Step 5: Commit**

```bash
git add app tests
git commit -m "feat: add members list, get and create endpoints"
```

---

### Task 4: Members update and delete (goal 1, part 2)

**Files:**
- Modify: `app/members.py`
- Test: `tests/test_members.py` (add tests)

**Interfaces:**
- Consumes: `MemberUpdate`, `Member`, `MemberId` from Task 3. `db_conn` fixture from Task 1.
- Produces: `PUT /members/{member_id}` and `DELETE /members/{member_id}`.

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_members.py -v`
Expected: the new tests FAIL with status 405.

- [ ] **Step 3: Implement the endpoints**

- `PUT "/{member_id}"`: `UPDATE members SET ... WHERE member_id = %(member_id)s RETURNING *`. Use `transaction()` and the same psycopg error mapping as `POST`. If no row returns, raise 404. Message `"Member updated"`.
- `DELETE "/{member_id}"` with status 204: `DELETE ... RETURNING member_id`. If no row returns, raise 404. Return `Response(status_code=204)`.
- Move the psycopg error mapping into one helper in `app/members.py`, so `POST` and `PUT` share it.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest -v`
Expected: all passed

- [ ] **Step 5: Commit**

```bash
git add app tests
git commit -m "feat: add members update and delete endpoints"
```

---

### Task 5: Members with subscriptions (goal 3)

**Files:**
- Create: `app/members_subscriptions.py`
- Modify: `app/main.py` (include the router)
- Test: `tests/test_members_subscriptions.py`

**Interfaces:**
- Consumes: `Member`, `MemberId` from Task 3. `get_conn`, `success`, `ApiError` from Task 1.
- Produces: `app.members_subscriptions.router` (`APIRouter(prefix="/members-subscriptions")`).
  - `Subscription`: `subscription_id: int`, `plan_id: int`, `plan_name: str`, `price: float`, `start_date: date`, `end_date: date`, `status: str`.
  - `MemberWithSubscriptions(Member)`: `subscriptions: list[Subscription]`.

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_members_subscriptions.py -v`
Expected: FAIL with status 404, because the routes do not exist.

- [ ] **Step 3: Implement the router with one shared query**

Both endpoints use this query. The list endpoint passes `member_id = None`.

```sql
SELECT m.member_id, m.full_name, m.email, m.phone, m.join_date, m.trainer_id,
       COALESCE(
         json_agg(json_build_object(
           'subscription_id', s.subscription_id, 'plan_id', s.plan_id,
           'plan_name', p.plan_name, 'price', p.price,
           'start_date', s.start_date, 'end_date', s.end_date, 'status', s.status)
           ORDER BY s.start_date, s.subscription_id
         ) FILTER (WHERE s.subscription_id IS NOT NULL),
         '[]'::json) AS subscriptions
FROM members m
LEFT JOIN subscriptions s ON s.member_id = m.member_id
LEFT JOIN membership_plans p ON p.plan_id = s.plan_id
WHERE %(member_id)s::int IS NULL OR m.member_id = %(member_id)s
GROUP BY m.member_id
ORDER BY m.member_id
```

Validate each row with `MemberWithSubscriptions`. If the single-member query returns no row, raise `ApiError(404, f"Member {member_id} not found")`.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest -v`
Expected: all passed

- [ ] **Step 5: Commit**

```bash
git add app tests
git commit -m "feat: add members with subscriptions endpoints"
```

---

### Task 6: Postman collection, README and grader check

**Files:**
- Create: `postman/debug-body-gym.postman_collection.json`
- Create: `README.md`

**Interfaces:**
- Consumes: all endpoints from Tasks 2 to 5.

- [ ] **Step 1: Write the Postman collection (schema v2.1)**

- Collection variable `baseUrl` = `http://localhost:8000`, and `memberId` with no value.
- Folders and requests, in this order:
  1. `Members (CRUD)`: list, create, get by id, update, delete. Then get by id again, which expects 404.
  2. `Membership Plans`: list, get by id (`/membership-plans/1`).
  3. `Members with Subscriptions`: list, get by id (`/members-subscriptions/2`).
- The create request sets `memberId` from `data.member_id` in its test script. Get, update and delete use `{{memberId}}`.
- Each request has one `pm.test` for the expected status code.
- The run creates and deletes one member. The sample data stays the same.

- [ ] **Step 2: Write `README.md`**

The README contains these sections:
- Requirements: Python 3.10 or later, and PostgreSQL on `localhost:5432`.
- Database setup:
  1. `createdb -U postgres debug_body_gym`
  2. `psql -U postgres -d debug_body_gym -f debug_body_gym.sql`
- Configuration: copy `.env.example` to `.env`. If your PostgreSQL password is not `postgres`, change `DATABASE_URL`. If `.env` does not exist, the API uses the default URL.
- Run: `python3 -m venv .venv`, `source .venv/bin/activate`, `pip install -r requirements.txt`, `uvicorn app.main:app --reload`. Swagger UI is at `http://localhost:8000/docs`.
- Endpoints: the three tables from the spec.
- Response format: the envelope, with one success example and one error example.
- A warning: a member delete also deletes the subscriptions and attendance of that member.
- Postman: import the collection file.
- Development: `uv sync`, `docker compose up -d`, `uv run pytest`. Tests use `debug_body_gym_test`.

- [ ] **Step 3: Check the collection file**

Run: `uv run python -c "import json; c = json.load(open('postman/debug-body-gym.postman_collection.json')); print(c['info']['schema'])"`
Expected: `https://schema.getpostman.com/json/collection/v2.1.0/collection.json`

- [ ] **Step 4: Check the grader path without uv**

In a new directory in the scratchpad, make a virtual environment with the system `python3`. Install from `requirements.txt` with `pip`. Then start the API from the repo against the Docker database.

```bash
python3 -m venv "$SCRATCH/grader-venv"
"$SCRATCH/grader-venv/bin/pip" install -r requirements.txt
"$SCRATCH/grader-venv/bin/uvicorn" app.main:app --port 8000
```

In a second shell, run `curl -s localhost:8000/members-subscriptions/2` and `curl -s localhost:8000/membership-plans`.
Expected: the install completes, and both responses have `"status":"success"`. If the install fails on the system Python, record the Python version and the error in the README requirements section.

- [ ] **Step 5: Run the full test suite**

Run: `uv run pytest -v`
Expected: all passed

- [ ] **Step 6: Commit**

```bash
git add postman README.md
git commit -m "docs: add README and Postman collection"
```
