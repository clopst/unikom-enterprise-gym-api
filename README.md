# Debug Body Gym API

A REST API for the Debug Body gym database (`debug_body_gym.sql`). It uses FastAPI, psycopg 3 and PostgreSQL.

## Requirements

- Python 3.10 or later.
- PostgreSQL on `localhost:5432`.

## Database setup

1. Create the database:

   ```bash
   createdb -U postgres debug_body_gym
   ```

2. Load the tables and the sample data:

   ```bash
   psql -U postgres -d debug_body_gym -f debug_body_gym.sql
   ```

## Configuration

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

If your PostgreSQL user or password is not `postgres`, change `DATABASE_URL` in `.env`.
If `.env` does not exist, the API uses this default URL:

```
postgresql://postgres:postgres@localhost:5432/debug_body_gym
```

## Run the API

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API is at `http://localhost:8000`. Swagger UI is at `http://localhost:8000/docs`.

If another program uses port 8000, start the API on a different port, for example `uvicorn app.main:app --port 8001`.
Then change the Postman `baseUrl` variable to the same port.

## Endpoints

### Members (CRUD)

| Method | Path | Success | Errors |
|--------|------|---------|--------|
| GET | `/members` | 200, list of members | none |
| GET | `/members/{member_id}` | 200, one member | 404 |
| POST | `/members` | 201, created member, `Location` header | 409, 422 |
| PUT | `/members/{member_id}` | 200, updated member | 404, 409, 422 |
| DELETE | `/members/{member_id}` | 204, no body | 404 |

> **Warning:** If you delete a member, the database also deletes the subscriptions and the attendance rows of that member (`ON DELETE CASCADE`).

Request body for `POST /members`:

```json
{
  "full_name": "Eka Putri",
  "email": "eka.p@email.com",
  "phone": "085699990000",
  "join_date": "2026-12-01",
  "trainer_id": 2
}
```

- `full_name` and `email` are required.
- `phone`, `join_date` and `trainer_id` are optional. If you omit `join_date`, the API uses the current date.
- The API stores the email in lowercase.

`PUT /members/{member_id}` replaces the full record. `full_name`, `email` and `join_date` are required.
If you omit `phone` or `trainer_id`, the value becomes `null`.

### Membership plans (read only)

| Method | Path | Success | Errors |
|--------|------|---------|--------|
| GET | `/membership-plans` | 200, list of plans | none |
| GET | `/membership-plans/{plan_id}` | 200, one plan | 404 |

### Members with subscriptions

| Method | Path | Success | Errors |
|--------|------|---------|--------|
| GET | `/members-subscriptions` | 200, list of members, each with subscriptions | none |
| GET | `/members-subscriptions/{member_id}` | 200, one member with subscriptions | 404 |

## Response format

All responses with a body use the same envelope.

Success:

```json
{
  "status": "success",
  "message": "Member with subscriptions found",
  "data": {
    "member_id": 2,
    "full_name": "Budi Santoso",
    "email": "budi.s@email.com",
    "phone": "085633334444",
    "join_date": "2026-02-05",
    "trainer_id": null,
    "subscriptions": [
      {
        "subscription_id": 2,
        "plan_id": 1,
        "plan_name": "Bulanan Reguler",
        "price": 350000.0,
        "start_date": "2026-02-05",
        "end_date": "2026-03-05",
        "status": "Expired"
      }
    ]
  }
}
```

Error:

```json
{ "status": "error", "message": "Member 99 not found", "data": null }
```

| Status | Condition |
|--------|-----------|
| 404 | No row with that key, or an unknown path. |
| 405 | The path does not support the HTTP method. |
| 409 | The email exists already. |
| 422 | The request body or a path parameter is not valid, or the `trainer_id` does not exist. |
| 500 | An unexpected error. |

## Postman

1. In Postman, select **Import** and select `postman/debug-body-gym.postman_collection.json`.
2. Start the API.
3. Run the collection. The default `baseUrl` is `http://localhost:8000`.

The "Members (CRUD)" folder creates one member, then updates and deletes it. The sample data does not change.
Each run uses a new email (`postman.<timestamp>@email.com`), so you can run the collection again at any time.

## Development

Development uses [uv](https://docs.astral.sh/uv/) and a PostgreSQL 19 container. You do not need them to run the API.

```bash
uv sync
docker compose up -d
uv run pytest
uv run uvicorn app.main:app --reload
```

The tests use a separate database, `debug_body_gym_test`. The tests do not change `debug_body_gym`.

If you change the dependencies, update `requirements.txt`:

```bash
uv export --no-dev --no-hashes --no-emit-project -o requirements.txt
```
