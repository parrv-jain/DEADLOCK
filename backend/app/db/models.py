"""The tables. Why they look like this: README.md in this folder.

Used only inside `app/db`. Everyone else gets the records from `records.py`.
"""

from datetime import date
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import JsonObject, UtcDateTime
from app.engine.objectives import Objective
from app.engine.plan_results import Outcome
from app.rules.models import Dataset
from app.schemas.extraction import IncidentType


def _one_of(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(f"'{value}'" for value in values)})"


class RuleCatalogueRow(Base):
    """A copy of the rules that a plan was made with. Never read for planning."""

    __tablename__ = "rule_catalogues"
    __table_args__ = (
        UniqueConstraint("hash", "dataset"),
        CheckConstraint("hash ~ '^[0-9a-f]{64}$'", name="hash"),
        CheckConstraint(_one_of("dataset", Dataset), name="dataset"),
    )

    hash: Mapped[str] = mapped_column(primary_key=True)
    dataset: Mapped[str]
    content: Mapped[JsonObject]
    created_at: Mapped[UtcDateTime] = mapped_column(server_default=func.now())


class OwnerRow(Base):
    """A browser that has saved something. Known only by the hash of its random key."""

    __tablename__ = "session_owners"
    __table_args__ = (CheckConstraint("octet_length(key_hash) = 32", name="key_hash"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    key_hash: Mapped[bytes] = mapped_column(unique=True)
    created_at: Mapped[UtcDateTime] = mapped_column(server_default=func.now())
    expires_at: Mapped[UtcDateTime] = mapped_column(index=True)


class SessionRow(Base):
    __tablename__ = "recovery_sessions"
    __table_args__ = (
        UniqueConstraint("id", "dataset"),
        UniqueConstraint("owner_id", "request_id"),  # Also the index for listing by owner.
        CheckConstraint(_one_of("incident", IncidentType), name="incident"),
        CheckConstraint("expires_at > last_active_at", name="expires_at"),
        CheckConstraint(_one_of("dataset", Dataset), name="dataset"),
        CheckConstraint("(dataset = 'synthetic') = (scenario_id IS NOT NULL)", name="scenario"),
        CheckConstraint("updated_at >= created_at", name="updated_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("session_owners.id", ondelete="CASCADE"))
    request_id: Mapped[UUID | None]  # Recognises a request that is sent again.
    dataset: Mapped[str]
    scenario_id: Mapped[str | None]
    incident: Mapped[str | None]
    created_at: Mapped[UtcDateTime] = mapped_column(server_default=func.now())
    updated_at: Mapped[UtcDateTime] = mapped_column(server_default=func.now())  # Data changed.
    last_active_at: Mapped[UtcDateTime] = mapped_column(server_default=func.now())  # Or opened.
    expires_at: Mapped[UtcDateTime] = mapped_column(index=True)


class CaseRevisionRow(Base):
    """The confirmed case, complete each time. The highest number is the current one."""

    __tablename__ = "case_revisions"
    __table_args__ = (
        CheckConstraint("number >= 1", name="number"),
        CheckConstraint("jsonb_typeof(case_state) = 'object'", name="case_state"),
        CheckConstraint("jsonb_typeof(preferences) = 'object'", name="preferences"),
    )

    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("recovery_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    number: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    format: Mapped[int]
    case_state: Mapped[JsonObject]
    preferences: Mapped[JsonObject]
    created_at: Mapped[UtcDateTime] = mapped_column(server_default=func.now())


class PlanRow(Base):
    """One planning result. Rows are added, never changed."""

    __tablename__ = "plans"
    __table_args__ = (
        UniqueConstraint("session_id", "version"),
        # These keep a plan within its own session and its own dataset.
        ForeignKeyConstraint(
            ["session_id", "dataset"],
            ["recovery_sessions.id", "recovery_sessions.dataset"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["session_id", "case_revision"],
            ["case_revisions.session_id", "case_revisions.number"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["catalogue_hash", "dataset"],
            ["rule_catalogues.hash", "rule_catalogues.dataset"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("version >= 1", name="version"),
        CheckConstraint("rule_max_age_days >= 0", name="rule_max_age_days"),
        CheckConstraint(_one_of("outcome", Outcome), name="outcome"),
        CheckConstraint("jsonb_typeof(snapshot) = 'object'", name="snapshot"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    session_id: Mapped[UUID]
    version: Mapped[int]
    case_revision: Mapped[int]
    dataset: Mapped[str]
    catalogue_hash: Mapped[str]
    as_of: Mapped[date]  # With the maximum age, decides which verifications were still valid.
    rule_max_age_days: Mapped[int]
    outcome: Mapped[str]
    format: Mapped[int]
    snapshot: Mapped[JsonObject]
    created_at: Mapped[UtcDateTime] = mapped_column(server_default=func.now())


class PlanOptionRow(Base):
    """Rank 0 is the recommended plan. The others are its alternatives."""

    __tablename__ = "plan_options"
    __table_args__ = (
        CheckConstraint("rank >= 0", name="rank"),
        CheckConstraint(_one_of("objective", Objective), name="objective"),
        CheckConstraint("elapsed_days >= 0 AND cost_paise >= 0 AND visits >= 0", name="totals"),
    )

    plan_id: Mapped[UUID] = mapped_column(
        ForeignKey("plans.id", ondelete="CASCADE"), primary_key=True
    )
    rank: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    objective: Mapped[str]
    is_complete: Mapped[bool]
    elapsed_days: Mapped[int]
    cost_paise: Mapped[int] = mapped_column(BigInteger)
    visits: Mapped[int]


class PlanActionRow(Base):
    __tablename__ = "plan_actions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["plan_id", "rank"], ["plan_options.plan_id", "plan_options.rank"], ondelete="CASCADE"
        ),
        UniqueConstraint("plan_id", "rank", "route_id"),
        CheckConstraint("number >= 1", name="number"),
        CheckConstraint("start_day >= 0 AND order_in_day >= 1", name="place"),
        CheckConstraint("duration_days >= 0", name="duration_days"),
    )

    plan_id: Mapped[UUID] = mapped_column(primary_key=True)
    rank: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    number: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    route_id: Mapped[str]
    item_id: Mapped[str]
    start_day: Mapped[int]
    order_in_day: Mapped[int]
    duration_days: Mapped[int]  # 0: the result comes at once.


class ReplanningEventRow(Base):
    """What happened between two plans of one session. Rows are added, never changed."""

    __tablename__ = "replanning_events"
    __table_args__ = (
        UniqueConstraint("session_id", "request_id"),
        ForeignKeyConstraint(
            ["session_id", "previous_version"],
            ["plans.session_id", "plans.version"],
            name="fk_replanning_events_previous_version",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["session_id", "resulting_version"],
            ["plans.session_id", "plans.version"],
            name="fk_replanning_events_resulting_version",
            ondelete="CASCADE",
        ),
        CheckConstraint("resulting_version = previous_version + 1", name="versions"),
        CheckConstraint("jsonb_typeof(event) = 'object'", name="event"),
        CheckConstraint("jsonb_typeof(changes) = 'object'", name="changes"),
    )

    session_id: Mapped[UUID] = mapped_column(primary_key=True)
    resulting_version: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    previous_version: Mapped[int]
    request_id: Mapped[UUID | None]
    event_type: Mapped[str]
    format: Mapped[int]
    event: Mapped[JsonObject]
    changes: Mapped[JsonObject]
    created_at: Mapped[UtcDateTime] = mapped_column(server_default=func.now())
