from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel

from app.db import MAX_PG_INT, get_conn
from app.errors import ApiError
from app.responses import success

router = APIRouter(prefix="/membership-plans", tags=["Membership Plans"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]
PlanId = Annotated[int, Path(ge=1, le=MAX_PG_INT)]


class MembershipPlan(BaseModel):
    plan_id: int
    plan_name: str
    duration_months: int
    price: float
    description: str | None


@router.get("")
def list_membership_plans(conn: Conn):
    rows = conn.execute(
        "SELECT plan_id, plan_name, duration_months, price, description "
        "FROM membership_plans ORDER BY plan_id"
    ).fetchall()
    plans = [MembershipPlan.model_validate(row) for row in rows]
    return success(plans, "Membership plans retrieved")


@router.get("/{plan_id}")
def get_membership_plan(plan_id: PlanId, conn: Conn):
    row = conn.execute(
        "SELECT plan_id, plan_name, duration_months, price, description "
        "FROM membership_plans WHERE plan_id = %s",
        (plan_id,),
    ).fetchone()
    if row is None:
        raise ApiError(404, f"Membership plan {plan_id} not found")
    return success(MembershipPlan.model_validate(row), "Membership plan found")
