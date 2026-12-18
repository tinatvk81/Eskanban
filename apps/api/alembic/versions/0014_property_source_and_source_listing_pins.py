# File: apps/api/alembic/versions/0014_property_source_and_source_listing_pins.py
"""collected catalogue: property provenance + personal source-listing pins

Revision ID: 0014
Revises: 0013
"""

import sqlalchemy as sa

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Provenance on property files: nullable, so existing manually created files stay valid.
    # Postgres UNIQUE treats NULLs as distinct, so ordinary files (source_listing_id IS NULL)
    # never conflict; two different users may each add the same source listing once.
    op.add_column(
        "properties",
        sa.Column("source_listing_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_properties_source_listing",
        "properties",
        "source_listings",
        ["source_listing_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_properties_source_listing_id", "properties", ["source_listing_id"]
    )
    op.create_unique_constraint(
        "uq_properties_owner_source", "properties", ["owner_user_id", "source_listing_id"]
    )

    # Personal pins on collected listings, separate from the agency inbox pins.
    op.create_table(
        "source_listing_pins",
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
            name="fk_source_listing_pins_agency_user",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_listing_id", "user_id", name="uq_source_listing_pins_user_listing"
        ),
    )
    op.create_index("ix_source_listing_pins_agency_id", "source_listing_pins", ["agency_id"])
    op.create_index(
        "ix_source_listing_pins_user_created",
        "source_listing_pins",
        ["agency_id", "user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_source_listing_pins_user_created", table_name="source_listing_pins")
    op.drop_index("ix_source_listing_pins_agency_id", table_name="source_listing_pins")
    op.drop_table("source_listing_pins")
    op.drop_constraint("uq_properties_owner_source", "properties", type_="unique")
    op.drop_index("ix_properties_source_listing_id", table_name="properties")
    op.drop_constraint("fk_properties_source_listing", "properties", type_="foreignkey")
    op.drop_column("properties", "source_listing_id")
