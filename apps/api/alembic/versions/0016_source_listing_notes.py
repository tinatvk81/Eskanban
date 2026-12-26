"""add source_listing_notes (personal private notes on collected listings)

Revision ID: 0016
Revises: 0015
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "source_listing_notes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("agency_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_listing_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("text", sa.String(length=1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["source_listing_id"], ["source_listings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["agency_id", "user_id"], ["users.agency_id", "users.id"],
            ondelete="CASCADE", name="fk_source_listing_notes_agency_user",
        ),
        sa.UniqueConstraint("source_listing_id", "user_id", name="uq_source_listing_notes_user_listing"),
        sa.CheckConstraint("length(trim(text)) > 0", name="ck_source_listing_notes_text_nonempty"),
    )
    op.create_index(
        "ix_source_listing_notes_user_listing",
        "source_listing_notes",
        ["user_id", "source_listing_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_source_listing_notes_user_listing", table_name="source_listing_notes")
    op.drop_table("source_listing_notes")
