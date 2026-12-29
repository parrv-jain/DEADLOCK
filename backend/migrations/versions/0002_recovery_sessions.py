"""Recovery sessions, case revisions, plans, events, and the rules that the plans used.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "recovery_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("access_key_hash", sa.LargeBinary(), nullable=False),
        sa.Column("dataset", sa.Text(), nullable=False),
        sa.Column("scenario_id", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(dataset = 'synthetic') = (scenario_id IS NOT NULL)",
            name=op.f("ck_recovery_sessions_scenario"),
        ),
        sa.CheckConstraint(
            "dataset IN ('official', 'synthetic')", name=op.f("ck_recovery_sessions_dataset")
        ),
        sa.CheckConstraint(
            "octet_length(access_key_hash) = 32", name=op.f("ck_recovery_sessions_access_key_hash")
        ),
        sa.CheckConstraint(
            "updated_at >= created_at", name=op.f("ck_recovery_sessions_updated_at")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recovery_sessions")),
        sa.UniqueConstraint("id", "dataset", name=op.f("uq_recovery_sessions_id_dataset")),
    )
    op.create_table(
        "rule_catalogues",
        sa.Column("hash", sa.Text(), nullable=False),
        sa.Column("dataset", sa.Text(), nullable=False),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "dataset IN ('official', 'synthetic')", name=op.f("ck_rule_catalogues_dataset")
        ),
        sa.CheckConstraint("hash ~ '^[0-9a-f]{64}$'", name=op.f("ck_rule_catalogues_hash")),
        sa.PrimaryKeyConstraint("hash", name=op.f("pk_rule_catalogues")),
        sa.UniqueConstraint("hash", "dataset", name=op.f("uq_rule_catalogues_hash_dataset")),
    )
    op.create_table(
        "case_revisions",
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("format", sa.Integer(), nullable=False),
        sa.Column("case_state", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("preferences", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(case_state) = 'object'", name=op.f("ck_case_revisions_case_state")
        ),
        sa.CheckConstraint(
            "jsonb_typeof(preferences) = 'object'", name=op.f("ck_case_revisions_preferences")
        ),
        sa.CheckConstraint("number >= 1", name=op.f("ck_case_revisions_number")),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["recovery_sessions.id"],
            name=op.f("fk_case_revisions_session_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("session_id", "number", name=op.f("pk_case_revisions")),
    )
    op.create_table(
        "plans",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("case_revision", sa.Integer(), nullable=False),
        sa.Column("dataset", sa.Text(), nullable=False),
        sa.Column("catalogue_hash", sa.Text(), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("rule_max_age_days", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("format", sa.Integer(), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("jsonb_typeof(snapshot) = 'object'", name=op.f("ck_plans_snapshot")),
        sa.CheckConstraint(
            "outcome IN ('complete', 'partial', 'blocked', "
            "'nothing_to_do', 'time_limit', 'failed')",
            name=op.f("ck_plans_outcome"),
        ),
        sa.CheckConstraint("rule_max_age_days >= 0", name=op.f("ck_plans_rule_max_age_days")),
        sa.CheckConstraint("version >= 1", name=op.f("ck_plans_version")),
        sa.ForeignKeyConstraint(
            ["catalogue_hash", "dataset"],
            ["rule_catalogues.hash", "rule_catalogues.dataset"],
            name=op.f("fk_plans_catalogue_hash_dataset"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["session_id", "case_revision"],
            ["case_revisions.session_id", "case_revisions.number"],
            name=op.f("fk_plans_session_id_case_revision"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["session_id", "dataset"],
            ["recovery_sessions.id", "recovery_sessions.dataset"],
            name=op.f("fk_plans_session_id_dataset"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plans")),
        sa.UniqueConstraint("session_id", "version", name=op.f("uq_plans_session_id_version")),
    )
    op.create_table(
        "plan_options",
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("rank", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("is_complete", sa.Boolean(), nullable=False),
        sa.Column("elapsed_days", sa.Integer(), nullable=False),
        sa.Column("cost_paise", sa.BigInteger(), nullable=False),
        sa.Column("visits", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "objective IN ('fastest', 'cheapest', 'fewest_visits', 'balanced')",
            name=op.f("ck_plan_options_objective"),
        ),
        sa.CheckConstraint(
            "elapsed_days >= 0 AND cost_paise >= 0 AND visits >= 0",
            name=op.f("ck_plan_options_totals"),
        ),
        sa.CheckConstraint("rank >= 0", name=op.f("ck_plan_options_rank")),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["plans.id"], name=op.f("fk_plan_options_plan_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("plan_id", "rank", name=op.f("pk_plan_options")),
    )
    op.create_table(
        "replanning_events",
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("resulting_version", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("previous_version", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("format", sa.Integer(), nullable=False),
        sa.Column("event", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("changes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(changes) = 'object'", name=op.f("ck_replanning_events_changes")
        ),
        sa.CheckConstraint(
            "jsonb_typeof(event) = 'object'", name=op.f("ck_replanning_events_event")
        ),
        sa.CheckConstraint(
            "resulting_version = previous_version + 1", name=op.f("ck_replanning_events_versions")
        ),
        sa.ForeignKeyConstraint(
            ["session_id", "previous_version"],
            ["plans.session_id", "plans.version"],
            name="fk_replanning_events_previous_version",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["session_id", "resulting_version"],
            ["plans.session_id", "plans.version"],
            name="fk_replanning_events_resulting_version",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "session_id", "resulting_version", name=op.f("pk_replanning_events")
        ),
    )
    op.create_table(
        "plan_actions",
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("rank", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("number", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("route_id", sa.Text(), nullable=False),
        sa.Column("item_id", sa.Text(), nullable=False),
        sa.Column("start_day", sa.Integer(), nullable=False),
        sa.Column("order_in_day", sa.Integer(), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False),
        sa.CheckConstraint("duration_days >= 0", name=op.f("ck_plan_actions_duration_days")),
        sa.CheckConstraint("number >= 1", name=op.f("ck_plan_actions_number")),
        sa.CheckConstraint(
            "start_day >= 0 AND order_in_day >= 1", name=op.f("ck_plan_actions_place")
        ),
        sa.ForeignKeyConstraint(
            ["plan_id", "rank"],
            ["plan_options.plan_id", "plan_options.rank"],
            name=op.f("fk_plan_actions_plan_id_rank"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("plan_id", "rank", "number", name=op.f("pk_plan_actions")),
        sa.UniqueConstraint(
            "plan_id", "rank", "route_id", name=op.f("uq_plan_actions_plan_id_rank_route_id")
        ),
    )


def downgrade() -> None:
    """Drops every table, so it refuses while somebody's case is stored."""
    sessions = op.get_bind().scalar(sa.text("SELECT count(*) FROM recovery_sessions"))
    if sessions:
        raise RuntimeError(f"{sessions} recovery sessions are stored. Delete them first.")
    op.drop_table("plan_actions")
    op.drop_table("replanning_events")
    op.drop_table("plan_options")
    op.drop_table("plans")
    op.drop_table("case_revisions")
    op.drop_table("rule_catalogues")
    op.drop_table("recovery_sessions")
