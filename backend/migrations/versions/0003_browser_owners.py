"""Browser ownership, expiry, the kind of loss, and protection against repeated requests.

Until now each session had its own key. Now a key belongs to a browser, which can own several
sessions. Existing sessions keep working with the key they had.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

NOW = sa.text("now()")
TIME = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "session_owners",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("key_hash", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", TIME, server_default=NOW, nullable=False),
        sa.Column("expires_at", TIME, nullable=False),
        sa.CheckConstraint("octet_length(key_hash) = 32", name=op.f("ck_session_owners_key_hash")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_session_owners")),
        sa.UniqueConstraint("key_hash", name=op.f("uq_session_owners_key_hash")),
    )
    op.create_index(op.f("ix_session_owners_expires_at"), "session_owners", ["expires_at"])

    op.add_column("recovery_sessions", sa.Column("owner_id", sa.Uuid()))
    op.add_column("recovery_sessions", sa.Column("incident", sa.Text()))
    op.add_column("recovery_sessions", sa.Column("request_id", sa.Uuid()))
    op.add_column("recovery_sessions", sa.Column("last_active_at", TIME, server_default=NOW))
    op.add_column("recovery_sessions", sa.Column("expires_at", TIME))
    op.execute("""
        INSERT INTO session_owners (id, key_hash, created_at, expires_at)
        SELECT gen_random_uuid(), access_key_hash, min(created_at), now() + interval '30 days'
        FROM recovery_sessions GROUP BY access_key_hash
    """)
    op.execute("""
        UPDATE recovery_sessions SET
            owner_id = session_owners.id,
            last_active_at = recovery_sessions.updated_at,
            expires_at = session_owners.expires_at
        FROM session_owners WHERE key_hash = access_key_hash
    """)
    for column in ("owner_id", "last_active_at", "expires_at"):
        op.alter_column("recovery_sessions", column, nullable=False)
    op.drop_column("recovery_sessions", "access_key_hash")  # Drops its check as well.
    op.create_foreign_key(
        op.f("fk_recovery_sessions_owner_id"),
        "recovery_sessions",
        "session_owners",
        ["owner_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        op.f("uq_recovery_sessions_owner_id_request_id"),
        "recovery_sessions",
        ["owner_id", "request_id"],
    )
    op.create_index(op.f("ix_recovery_sessions_expires_at"), "recovery_sessions", ["expires_at"])
    op.create_check_constraint(
        op.f("ck_recovery_sessions_incident"),
        "recovery_sessions",
        "incident IN ('flood', 'fire', 'theft', 'other')",
    )
    op.create_check_constraint(
        op.f("ck_recovery_sessions_expires_at"), "recovery_sessions", "expires_at > last_active_at"
    )

    op.add_column("replanning_events", sa.Column("request_id", sa.Uuid()))
    op.create_unique_constraint(
        op.f("uq_replanning_events_session_id_request_id"),
        "replanning_events",
        ["session_id", "request_id"],
    )


def downgrade() -> None:
    """Keeps every session, with the key of its owner. Loses the kind of loss and the expiry."""
    op.drop_constraint(
        op.f("uq_replanning_events_session_id_request_id"), "replanning_events", type_="unique"
    )
    op.drop_column("replanning_events", "request_id")

    op.add_column("recovery_sessions", sa.Column("access_key_hash", sa.LargeBinary()))
    op.execute("""
        UPDATE recovery_sessions SET access_key_hash = key_hash
        FROM session_owners WHERE session_owners.id = owner_id
    """)
    op.alter_column("recovery_sessions", "access_key_hash", nullable=False)
    op.create_check_constraint(
        op.f("ck_recovery_sessions_access_key_hash"),
        "recovery_sessions",
        "octet_length(access_key_hash) = 32",
    )
    # Dropping a column also drops its indexes and constraints.
    for column in ("owner_id", "incident", "request_id", "expires_at", "last_active_at"):
        op.drop_column("recovery_sessions", column)
    op.drop_table("session_owners")
