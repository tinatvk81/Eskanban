"""add agency default theme/currency and per-user overrides

Revision ID: 0015
Revises: 0014
"""
from alembic import op
import sqlalchemy as sa

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "agencies",
        sa.Column("default_theme", sa.String(length=10), nullable=False, server_default="dark"),
    )
    op.add_column(
        "agencies",
        sa.Column("default_currency", sa.String(length=10), nullable=False, server_default="toman"),
    )
    op.create_check_constraint(
        "default_theme_valid", "agencies", "default_theme IN ('light', 'dark')"
    )
    op.create_check_constraint(
        "default_currency_valid", "agencies", "default_currency IN ('toman', 'rial')"
    )

    op.add_column("users", sa.Column("theme_override", sa.String(length=10), nullable=True))
    op.add_column("users", sa.Column("currency_override", sa.String(length=10), nullable=True))
    op.create_check_constraint(
        "theme_override_valid",
        "users",
        "theme_override IS NULL OR theme_override IN ('light', 'dark')",
    )
    op.create_check_constraint(
        "currency_override_valid",
        "users",
        "currency_override IS NULL OR currency_override IN ('toman', 'rial')",
    )


def downgrade() -> None:
    op.drop_constraint("currency_override_valid", "users", type_="check")
    op.drop_constraint("theme_override_valid", "users", type_="check")
    op.drop_column("users", "currency_override")
    op.drop_column("users", "theme_override")

    op.drop_constraint("default_currency_valid", "agencies", type_="check")
    op.drop_constraint("default_theme_valid", "agencies", type_="check")
    op.drop_column("agencies", "default_currency")
    op.drop_column("agencies", "default_theme")