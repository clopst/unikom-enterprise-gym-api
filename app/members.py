from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, Path, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

from app.db import MAX_PG_INT, get_conn
from app.errors import ApiError
from app.responses import success

router = APIRouter(prefix="/members", tags=["Members"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]
MemberId = Annotated[int, Path(ge=1, le=MAX_PG_INT)]

SELECT_ALL_MEMBERS = """
    SELECT member_id, full_name, email, phone, join_date, trainer_id
    FROM members
    ORDER BY member_id
"""

SELECT_MEMBER = """
    SELECT member_id, full_name, email, phone, join_date, trainer_id
    FROM members
    WHERE member_id = %s
"""

INSERT_MEMBER = """
    INSERT INTO members (full_name, email, phone, join_date, trainer_id)
    VALUES (%(full_name)s, %(email)s, %(phone)s,
            COALESCE(%(join_date)s, CURRENT_DATE), %(trainer_id)s)
    RETURNING member_id, full_name, email, phone, join_date, trainer_id
"""

UPDATE_MEMBER = """
    UPDATE members
    SET full_name = %(full_name)s, email = %(email)s, phone = %(phone)s,
        join_date = %(join_date)s, trainer_id = %(trainer_id)s
    WHERE member_id = %(member_id)s
    RETURNING member_id, full_name, email, phone, join_date, trainer_id
"""

DELETE_MEMBER = "DELETE FROM members WHERE member_id = %s RETURNING member_id"


class Member(BaseModel):
    member_id: int
    full_name: str
    email: str
    phone: str | None
    join_date: date | None
    trainer_id: int | None


class MemberIn(BaseModel):
    """The fields that a client sends to create or update a member."""

    model_config = ConfigDict(extra="forbid")

    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    email: EmailStr
    phone: Annotated[str, StringConstraints(max_length=20)] | None = None
    trainer_id: Annotated[int, Field(ge=1, le=MAX_PG_INT)] | None = None

    @field_validator("email")
    @classmethod
    def email_lowercase(cls, value: str) -> str:
        # The database UNIQUE check is case-sensitive. Store lowercase to find duplicates.
        value = value.lower()
        if len(value) > 100:
            raise ValueError("Email must have 100 characters or fewer")
        return value


class MemberCreate(MemberIn):
    join_date: date | None = None


class MemberUpdate(MemberIn):
    join_date: date


@contextmanager
def write_errors(body: MemberIn) -> Iterator[None]:
    """Change the database errors of a member write into API errors."""
    try:
        yield
    except psycopg.errors.UniqueViolation:
        raise ApiError(409, f"Email {body.email} already exists") from None
    except psycopg.errors.ForeignKeyViolation:
        raise ApiError(422, f"Trainer {body.trainer_id} not found") from None


@router.get("")
def list_members(conn: Conn):
    rows = conn.execute(SELECT_ALL_MEMBERS).fetchall()
    return success([Member.model_validate(row) for row in rows], "Members retrieved")


@router.get("/{member_id}")
def get_member(member_id: MemberId, conn: Conn):
    row = conn.execute(SELECT_MEMBER, (member_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"Member {member_id} not found")
    return success(Member.model_validate(row), "Member found")


@router.post("", status_code=201)
def create_member(body: MemberCreate, conn: Conn):
    with write_errors(body), conn.transaction():
        row = conn.execute(INSERT_MEMBER, body.model_dump()).fetchone()
    member = Member.model_validate(row)
    return success(
        member,
        "Member created",
        status_code=201,
        headers={"Location": f"/members/{member.member_id}"},
    )


@router.put("/{member_id}")
def update_member(member_id: MemberId, body: MemberUpdate, conn: Conn):
    with write_errors(body), conn.transaction():
        row = conn.execute(UPDATE_MEMBER, {**body.model_dump(), "member_id": member_id}).fetchone()
    if row is None:
        raise ApiError(404, f"Member {member_id} not found")
    return success(Member.model_validate(row), "Member updated")


@router.delete("/{member_id}", status_code=204)
def delete_member(member_id: MemberId, conn: Conn):
    # The schema uses ON DELETE CASCADE. This also deletes the subscriptions and attendance.
    with conn.transaction():
        row = conn.execute(DELETE_MEMBER, (member_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"Member {member_id} not found")
    return Response(status_code=204)
