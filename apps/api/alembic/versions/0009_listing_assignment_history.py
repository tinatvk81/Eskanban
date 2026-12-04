"""add responsible user and append-only listing inbox events

Revision ID: 0009
Revises: 0008
"""
from alembic import op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "listing_inbox",
        sa.Column("assigned_user_id", sa.Uuid(), nullable=True),
    )

    # Existing inbox rows go to an active agency Manager where possible; otherwise
    # they go to the earliest active agency user. Fail rather than leave an ownerless
    # inbox row when the agency has no active users.
    op.execute(
        """
        UPDATE listing_inbox AS inbox
        SET assigned_user_id = (
            SELECT users.id
            FROM users
            WHERE users.agency_id = inbox.agency_id
              AND users.is_active IS TRUE
            ORDER BY CASE WHEN users.role = 'manager' THEN 0 ELSE 1 END,
                     users.created_at ASC, users.id ASC
            LIMIT 1
        )
        """
    )
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM listing_inbox WHERE assigned_user_id IS NULL) THEN
                RAISE EXCEPTION 'cannot migrate listing inbox: an agency has no assignable user';
            END IF;
        END $$;
        """
    )
    op.alter_column("listing_inbox", "assigned_user_id", nullable=False)
    # Composite keys make cross-agency assignment impossible even if a future
    # service accidentally bypasses the tenant-scoped User lookup.
    op.create_unique_constraint("uq_users_agency_id_id", "users", ["agency_id", "id"])
    op.create_unique_constraint(
        "uq_listing_inbox_agency_id_id", "listing_inbox", ["agency_id", "id"]
    )
    op.create_foreign_key(
        "fk_listing_inbox_agency_assigned_user",
        "listing_inbox",
        "users",
        ["agency_id", "assigned_user_id"],
        ["agency_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_listing_inbox_agency_assigned_status",
        "listing_inbox",
        ["agency_id", "assigned_user_id", "status"],
    )

    op.create_table(
        "listing_inbox_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agency_id", sa.Uuid(), nullable=False),
        sa.Column("listing_inbox_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=20), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("previous_assigned_user_id", sa.Uuid(), nullable=True),
        sa.Column("assigned_user_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.String(length=1000), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["agency_id", "listing_inbox_id"], ["listing_inbox.agency_id", "listing_inbox.id"],
            ondelete="CASCADE", name="fk_listing_inbox_events_agency_inbox",
        ),
        sa.ForeignKeyConstraint(
            ["agency_id", "actor_user_id"], ["users.agency_id", "users.id"],
            ondelete="RESTRICT", name="fk_listing_inbox_events_agency_actor",
        ),
        sa.ForeignKeyConstraint(
            ["agency_id", "previous_assigned_user_id"], ["users.agency_id", "users.id"],
            ondelete="RESTRICT", name="fk_listing_inbox_events_agency_previous_assignee",
        ),
        sa.ForeignKeyConstraint(
            ["agency_id", "assigned_user_id"], ["users.agency_id", "users.id"],
            ondelete="RESTRICT", name="fk_listing_inbox_events_agency_assignee",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "event_type IN ('rejected', 'assigned')",
            name="ck_listing_inbox_events_event_type_valid",
        ),
        sa.CheckConstraint(
            "(event_type = 'rejected' AND reason IS NOT NULL AND length(trim(reason)) > 0 "
            "AND previous_assigned_user_id IS NULL AND assigned_user_id IS NOT NULL) "
            "OR (event_type = 'assigned' AND reason IS NULL "
            "AND previous_assigned_user_id IS NOT NULL AND assigned_user_id IS NOT NULL)",
            name="ck_listing_inbox_events_event_payload_valid",
        ),
    )
    op.create_index(
        "ix_listing_inbox_events_inbox_created",
        "listing_inbox_events",
        ["listing_inbox_id", "created_at"],
    )
    op.create_index(
        "ix_listing_inbox_events_agency_id",
        "listing_inbox_events",
        ["agency_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_listing_inbox_events_agency_id", table_name="listing_inbox_events")
    op.drop_index("ix_listing_inbox_events_inbox_created", table_name="listing_inbox_events")
    op.drop_table("listing_inbox_events")
    op.drop_index("ix_listing_inbox_agency_assigned_status", table_name="listing_inbox")
    op.drop_constraint(
        "fk_listing_inbox_agency_assigned_user", "listing_inbox", type_="foreignkey"
    )
    op.drop_column("listing_inbox", "assigned_user_id")
    op.drop_constraint("uq_listing_inbox_agency_id_id", "listing_inbox", type_="unique")
    op.drop_constraint("uq_users_agency_id_id", "users", type_="unique")
