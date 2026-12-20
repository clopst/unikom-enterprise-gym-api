from collections.abc import Iterator

import psycopg
from fastapi import Request

# The largest value of the PostgreSQL INT type.
MAX_PG_INT = 2_147_483_647


def get_conn(request: Request) -> Iterator[psycopg.Connection]:
    """Give one connection from the pool to a route."""
    with request.app.state.pool.connection() as conn:
        yield conn
