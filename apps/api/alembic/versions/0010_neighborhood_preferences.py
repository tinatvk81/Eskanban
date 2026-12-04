"""add per-user neighborhood preferences

Revision ID: 0010
Revises: 0009
"""
from alembic import op
import sqlalchemy as sa

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "neighborhood_preferences",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agency_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("city_id", sa.Integer(), nullable=False),
        sa.Column("district", sa.String(length=80), nullable=False),
        sa.Column("mode", sa.String(length=10), nullable=False),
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
            ["agency_id", "user_id"],
            ["users.agency_id", "users.id"],
            ondelete="CASCADE",
            name="fk_neighborhood_preferences_agency_user",
        ),
        sa.ForeignKeyConstraint(
            ["city_id"],
            ["cities.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "agency_id",
            "user_id",
            "city_id",
            "district",
            name="uq_neighborhood_preferences_user_city_district",
        ),
        sa.CheckConstraint(
            "mode IN ('include', 'exclude')",
            name="ck_neighborhood_preferences_mode_valid",
        ),
        sa.CheckConstraint(
            "length(trim(district)) > 0",
            name="ck_neighborhood_preferences_district_nonempty",
        ),
    )
    op.create_index(
        "ix_neighborhood_preferences_agency_id",
        "neighborhood_preferences",
        ["agency_id"],
    )
    op.create_index(
        "ix_neighborhood_preferences_user_city",
        "neighborhood_preferences",
        ["agency_id", "user_id", "city_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_neighborhood_preferences_user_city",
        table_name="neighborhood_preferences",
    )
    op.drop_index(
        "ix_neighborhood_preferences_agency_id",
        table_name="neighborhood_preferences",
    )
    op.drop_table("neighborhood_preferences")
