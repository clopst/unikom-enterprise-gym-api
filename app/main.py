from contextlib import asynccontextmanager

from fastapi import FastAPI
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import get_settings
from app.errors import register_error_handlers
from app.members import router as members_router
from app.members_subscriptions import router as members_subscriptions_router
from app.membership_plans import router as membership_plans_router


def create_app(database_url: str | None = None) -> FastAPI:
    url = database_url or get_settings().database_url

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool = ConnectionPool(url, kwargs={"row_factory": dict_row}, open=False)
        pool.open()
        app.state.pool = pool
        yield
        pool.close()

    app = FastAPI(title="Debug Body Gym API", lifespan=lifespan)
    register_error_handlers(app)
    app.include_router(members_router)
    app.include_router(membership_plans_router)
    app.include_router(members_subscriptions_router)
    return app


app = create_app()
