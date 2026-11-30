"""Allow unknown corner and ownership share values on Property.

Revision ID: 0008
Revises: 0007
"""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("properties", "is_corner", existing_type=sa.Boolean(),
                    nullable=True, server_default=None)
    op.alter_column("properties", "ownership_dang", existing_type=sa.SmallInteger(),
                    nullable=True, server_default=None)


def downgrade() -> None:
    # A downgrade cannot represent unknown; restore historical defaults explicitly.
    op.execute("UPDATE properties SET is_corner = false WHERE is_corner IS NULL")
    op.execute("UPDATE properties SET ownership_dang = 6 WHERE ownership_dang IS NULL")
    op.alter_column("properties", "is_corner", existing_type=sa.Boolean(),
                    nullable=False, server_default=sa.text("false"))
    op.alter_column("properties", "ownership_dang", existing_type=sa.SmallInteger(),
                    nullable=False, server_default="6")
