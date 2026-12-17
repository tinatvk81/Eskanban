# File: apps/api/alembic/versions/0013_source_listing_hides.py
"""add per-user permanent hide for collected (not-yet-adopted) source listings

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "source_listing_hides",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agency_id", sa.Uuid(), nullable=False),
        sa.Column("source_listing_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["source_listing_id"], ["source_listings.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["agency_id", "user_id"],
            ["users.agency_id", "users.id"],
            ondelete="CASCADE",
            name="fk_source_listing_hides_agency_user",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_listing_id", "user_id", name="uq_source_listing_hides_user_listing"
        ),
    )
    op.create_index("ix_source_listing_hides_agency_id", "source_listing_hides", ["agency_id"])
    op.create_index(
        "ix_source_listing_hides_user_created",
        "source_listing_hides",
        ["agency_id", "user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_source_listing_hides_user_created", table_name="source_listing_hides")
    op.drop_index("ix_source_listing_hides_agency_id", table_name="source_listing_hides")
    op.drop_table("source_listing_hides")