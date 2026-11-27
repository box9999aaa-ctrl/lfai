"""Phase 3: case ownership, decision journal, notifications.

Revision ID: 0003_cases_people_in_loop
Revises: 0002_auth_tables
Create Date: 2026-11-27
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_cases_people_in_loop"
down_revision: str | None = "0002_auth_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Nullable on purpose: phase-0 rows have no owner. The API never shows an
    # owner-less case to a client, only to staff.
    op.add_column(
        "cases",
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id"), nullable=True),
    )
    op.create_index("ix_cases_organization_id", "cases", ["organization_id"])

    op.create_table(
        "decision_log",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("actor_role", sa.String(length=16), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("from_status", sa.String(length=64), nullable=False),
        sa.Column("to_status", sa.String(length=64), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_decision_log_case_id", "decision_log", ["case_id"])
    op.create_index("ix_decision_log_decided_at", "decision_log", ["decided_at"])
    # The journal is append-only: refuse UPDATE and DELETE at the database level.
    op.execute(
        """
        CREATE FUNCTION decision_log_append_only() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'decision_log is append-only';
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER decision_log_no_update_delete
        BEFORE UPDATE OR DELETE ON decision_log
        FOR EACH ROW EXECUTE FUNCTION decision_log_append_only()
        """
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("recipient_role", sa.String(length=16), nullable=False),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id"), nullable=True),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_notifications_recipient_role", "notifications", ["recipient_role"])
    op.create_index("ix_notifications_organization_id", "notifications", ["organization_id"])


def downgrade() -> None:
    op.drop_index("ix_notifications_organization_id", table_name="notifications")
    op.drop_index("ix_notifications_recipient_role", table_name="notifications")
    op.drop_table("notifications")
    op.execute("DROP TRIGGER decision_log_no_update_delete ON decision_log")
    op.execute("DROP FUNCTION decision_log_append_only()")
    op.drop_index("ix_decision_log_decided_at", table_name="decision_log")
    op.drop_index("ix_decision_log_case_id", table_name="decision_log")
    op.drop_table("decision_log")
    op.drop_index("ix_cases_organization_id", table_name="cases")
    op.drop_column("cases", "organization_id")
