# Gym REST API: design

Date: 2026-12-20

## Intent

This project is a course assignment. It is a REST API for the gym database in
`debug_body_gym.sql`. The tester tests the API in Postman. A good result has
these properties:

- Each endpoint works from Postman.
- Each response has correct JSON and a correct HTTP status code.
- The API follows the REST standard where possible.

## Goals

1. Full CRUD (create, read, update, delete) on the `members` table.
2. Read endpoints on the `membership_plans` table: list all rows, and get one row by key.
3. Read endpoints for members with their subscriptions: list all, and get one member by key.

## Non-goals

- Authentication and authorization.
- Pagination, filters and sorting parameters.
- CRUD on other tables (`trainers`, `subscriptions`, `attendance`).
- `PATCH` (partial update). `PUT` is the only update method.
- A frontend, and deployment to a server.

## Anti-goals

The result fails, even if it works, in these conditions:

- The code builds SQL with string formatting. All queries must use psycopg parameters (`%s`).
- An error response uses the FastAPI default format instead of the envelope.
- An error returns status 200.

## Constraints

- Language: Python. Framework: FastAPI.
- Database: PostgreSQL. Data access: hand-written SQL with psycopg 3. Do not use an ORM.
- The schema and sample data come from `debug_body_gym.sql`. Do not change this file.

## Approaches

### Scope of goals 1 and 2

- A. CRUD on `members`, and goal 2 is the read part of that CRUD. This is the smallest build, but goal 2 adds nothing new.
- **B. CRUD on `members`, and goal 2 on `membership_plans`. Picked.** Each goal shows separate work in Postman.
- C. CRUD on all five tables. This is more than the assignment asks for.

### Data access

- A. SQLAlchemy ORM with Pydantic schemas. Standard in FastAPI, and goal 3 is simple. But it adds a model layer.
- **B. Raw SQL with psycopg 3. Picked by the user.** Each query is visible. Goal 3 needs `json_agg` or manual grouping.
- C. SQLModel. Fewer files, but newer and with thin documentation for relationships.

### URL for goal 3

- A. A query parameter, `GET /members?include=subscriptions`. More standard REST.
- **B. A separate path, `GET /members-subscriptions`. Picked by the user.** The tester sees goal 3 as a separate API in Postman.

## Decided design

### Endpoints

Goal 1, `members` CRUD:

| Method | Path | Success | Errors |
|--------|------|---------|--------|
| GET | `/members` | 200, list | none |
| GET | `/members/{member_id}` | 200, one member | 404 |
| POST | `/members` | 201, created member, `Location` header | 409, 422 |
| PUT | `/members/{member_id}` | 200, updated member | 404, 409, 422 |
| DELETE | `/members/{member_id}` | 204, no body | 404 |

Goal 2, `membership_plans` read only:

| Method | Path | Success | Errors |
|--------|------|---------|--------|
| GET | `/membership-plans` | 200, list | none |
| GET | `/membership-plans/{plan_id}` | 200, one plan | 404 |

Goal 3, members with subscriptions:

| Method | Path | Success | Errors |
|--------|------|---------|--------|
| GET | `/members-subscriptions` | 200, list of members, each with subscriptions | none |
| GET | `/members-subscriptions/{member_id}` | 200, one member with subscriptions | 404 |

The key in each path is the primary key of the table (`member_id`, `plan_id`).

### Response envelope

All responses with a body use this envelope:

```json
{ "status": "success", "message": "Member found", "data": { "member_id": 1 } }
{ "status": "error", "message": "Member 99 not found", "data": null }
```

- `data` is an object for one item and a list for many items.
- An empty list is a success with `"data": []`, not a 404.
- `DELETE` returns 204 without a body, because HTTP does not permit a body with 204.

### Error mapping

| Condition | Status |
|-----------|--------|
| No row with that key | 404 |
| The email exists already (`UniqueViolation`) | 409 |
| The `trainer_id` does not exist (`ForeignKeyViolation`) | 422 |
| The request body or path parameter is not valid | 422 |
| An unexpected error | 500 |

The API changes the FastAPI validation errors (422) into the envelope. The
`message` tells which field is wrong.

### Member request body

`POST /members`:

| Field | Rule |
|-------|------|
| `full_name` | Required. A string of 1 to 100 characters. |
| `email` | Required. A valid email address of 100 characters or fewer. |
| `phone` | Optional. A string of 20 characters or fewer, or null. |
| `join_date` | Optional. An ISO date. If it is omitted, the database default (current date) applies. |
| `trainer_id` | Optional. An integer, or null. |

`PUT /members/{member_id}` replaces the full record. `full_name`, `email` and
`join_date` are required. If `phone` or `trainer_id` is omitted, the value
becomes null.

### Delete behavior

The schema uses `ON DELETE CASCADE` on `subscriptions.member_id` and
`attendance.member_id`. A member delete also deletes the subscriptions and
the attendance rows of that member. The README must say this.

### Goal 3 response shape

```json
{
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
```

- One SQL query builds the list with `json_agg`. It joins `members`, `subscriptions` and `membership_plans`.
- A member without subscriptions has `"subscriptions": []`, not null.
- The list sorts members by `member_id` and subscriptions by `start_date`.

### Data format

- Dates use ISO 8601 (`YYYY-MM-DD`).
- `price` is a JSON number.

### Environment

The tester runs the project directly on their machine. The tester starts the
API with `uvicorn`, and PostgreSQL runs locally on the default port 5432.

- The API reads the database URL from a `.env` file. The repo has a `.env.example` file.
- `.env.example` points to `localhost:5432`, the database `debug_body_gym`, and the user `postgres`.
- If `.env` does not exist, the API uses the same default values as `.env.example`.
- The README gives the tester steps to create the database and load `debug_body_gym.sql` with `psql`.
- For development only, `docker-compose.yml` starts PostgreSQL on host port 5432.
- At the first start, Docker loads `debug_body_gym.sql` through `/docker-entrypoint-initdb.d`.
- The API does not need Docker. The tester does not need Docker.

### Python tools

- For development, use `uv`. `pyproject.toml` and `uv.lock` hold the dependencies.
- The tester does not need `uv`. The tester installs the packages from `requirements.txt` with `pip`, then runs `uvicorn`.
- Make `requirements.txt` with `uv export`. Commit it, and update it each time the dependencies change.

### Deliverables

- The API source code.
- `docker-compose.yml` for PostgreSQL, for development only.
- `pyproject.toml` and `uv.lock` for development.
- `requirements.txt` for the tester, made with `uv export`.
- A Postman collection (v2.1) with one request for each endpoint. The `baseUrl` variable is `http://localhost:8000`.
- A README with the steps to load the database and start the API with `uvicorn`.
- Automated tests for each endpoint.
- The tests use a separate database, `debug_body_gym_test`. The tests must not change the data in `debug_body_gym`.

## Calls made by Claude

The user did not decide these items. They are Claude's proposals.

- The response envelope format.
- The status codes in the error mapping, for example 422 for an unknown `trainer_id`.
- The `PUT` rules for omitted fields.
- `price` as a JSON number, not a string.
- All response messages in English, and paths without an `/api/` prefix. The user did not give a template from the assignment brief.
- Default connection values when `.env` does not exist.
- A separate test database, so that the tests do not change the tester's data.
- A connection pool (`psycopg_pool`) and the `dict_row` row factory.

## Left to the builder

- The file and module structure of the code.
- The Python version. The local machine has Python 3.15. If a dependency has no wheel for 3.15, pin an older Python with `uv`.
- The PostgreSQL image version.
- The test setup, and the method to reset the data between tests.
