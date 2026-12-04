"""add agency-wide neighborhood exclusions

Revision ID: 0011
Revises: 0010
"""
from alembic import op
import sqlalchemy as sa

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agency_neighborhood_exclusions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agency_id", sa.Uuid(), nullable=False),
        sa.Column("city_id", sa.Integer(), nullable=False),
        sa.Column("district", sa.String(length=80), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["agency_id"],
            ["agencies.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["city_id"],
            ["cities.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "agency_id",
            "city_id",
            "district",
            name="uq_agency_neighborhood_exclusions_city_district",
        ),
        sa.CheckConstraint(
            "length(trim(district)) > 0",
            name="ck_agency_neighborhood_exclusions_district_nonempty",
        ),
    )
    op.create_index(
        "ix_agency_neighborhood_exclusions_agency_id",
        "agency_neighborhood_exclusions",
        ["agency_id"],
    )
    op.create_index(
        "ix_agency_neighborhood_exclusions_agency_city",
        "agency_neighborhood_exclusions",
        ["agency_id", "city_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_agency_neighborhood_exclusions_agency_city",
        table_name="agency_neighborhood_exclusions",
    )
    op.drop_index(
        "ix_agency_neighborhood_exclusions_agency_id",
        table_name="agency_neighborhood_exclusions",
    )
    op.drop_table("agency_neighborhood_exclusions")
