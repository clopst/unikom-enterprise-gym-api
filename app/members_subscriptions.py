from datetime import date
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.db import get_conn
from app.errors import ApiError
from app.members import Member, MemberId
from app.responses import success

router = APIRouter(prefix="/members-subscriptions", tags=["Members with Subscriptions"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]

# One query for both endpoints. If member_id is NULL, the query gives all members.
# json_agg puts the subscriptions of each member into one JSON list.
SELECT_MEMBERS_WITH_SUBSCRIPTIONS = """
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
"""


class Subscription(BaseModel):
    subscription_id: int
    plan_id: int
    plan_name: str
    price: float
    start_date: date
    end_date: date
    status: str | None


class MemberWithSubscriptions(Member):
    subscriptions: list[Subscription]


@router.get("")
def list_members_with_subscriptions(conn: Conn):
    rows = conn.execute(SELECT_MEMBERS_WITH_SUBSCRIPTIONS, {"member_id": None}).fetchall()
    members = [MemberWithSubscriptions.model_validate(row) for row in rows]
    return success(members, "Members with subscriptions retrieved")


@router.get("/{member_id}")
def get_member_with_subscriptions(member_id: MemberId, conn: Conn):
    row = conn.execute(SELECT_MEMBERS_WITH_SUBSCRIPTIONS, {"member_id": member_id}).fetchone()
    if row is None:
        raise ApiError(404, f"Member {member_id} not found")
    return success(MemberWithSubscriptions.model_validate(row), "Member with subscriptions found")
