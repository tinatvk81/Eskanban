"""Expand source listing fields and add append-only extraction evidence.

Revision ID: 0007
Revises: 0006
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = [
        sa.Column("seller_type", sa.String(20), nullable=True),
        sa.Column("province_name", sa.String(100), nullable=True),
        sa.Column("city_name", sa.String(100), nullable=True),
        sa.Column("location_raw", sa.String(500), nullable=True),
        sa.Column("location_url", sa.String(500), nullable=True),
        sa.Column("land_area_m2", sa.Numeric(10, 2), nullable=True),
        sa.Column("built_area_m2", sa.Numeric(10, 2), nullable=True),
        sa.Column("rooms", sa.Integer(), nullable=True),
        sa.Column("floor", sa.Integer(), nullable=True),
        sa.Column("total_floors", sa.Integer(), nullable=True),
        sa.Column("total_units", sa.Integer(), nullable=True),
        sa.Column("build_year", sa.Integer(), nullable=True),
        sa.Column("direction", sa.String(10), nullable=True),
        sa.Column("is_corner", sa.Boolean(), nullable=True),
        sa.Column("amenities", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("custom_amenities", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("document_type", sa.String(20), nullable=True),
        sa.Column("document_note", sa.String(200), nullable=True),
        sa.Column("ownership_dang", sa.Integer(), nullable=True),
        sa.Column("is_divided", sa.Boolean(), nullable=True),
        sa.Column("deed_scope", sa.String(20), nullable=True),
        sa.Column("ownership_kind", sa.String(10), nullable=True),
        sa.Column("occupancy", sa.String(20), nullable=True),
        sa.Column("vacate_date", sa.Date(), nullable=True),
        sa.Column("price_per_m2", sa.BigInteger(), nullable=True),
        sa.Column("convertible_options", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("price_status", sa.String(20), nullable=True),
        sa.Column("price_note", sa.String(500), nullable=True),
        sa.Column("contract_end_date", sa.Date(), nullable=True),
        sa.Column("delivery_date", sa.Date(), nullable=True),
        sa.Column("payment_terms", sa.String(1000), nullable=True),
    ]
    for column in columns:
        op.add_column("source_listings", column)
    op.create_check_constraint(
        "ck_source_listings_seller_type_valid",
        "source_listings",
        "seller_type IS NULL OR seller_type IN ('private_person', 'agency', 'unknown')",
    )
    op.create_check_constraint(
        "ck_source_listings_price_status_valid",
        "source_listings",
        "price_status IS NULL OR price_status IN ('numeric', 'negotiable', 'undisclosed', 'unknown')",
    )
    op.create_table(
        "source_listing_field_evidence",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_listing_id", sa.Uuid(), nullable=False),
        sa.Column("field_name", sa.String(60), nullable=False),
        sa.Column("observed_value", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("source_section", sa.String(80), nullable=False),
        sa.Column("extraction_method", sa.String(40), nullable=False),
        sa.Column("confidence", sa.Numeric(4, 3), nullable=True),
        sa.Column("conflict_detected", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["source_listing_id"], ["source_listings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("confidence IS NULL OR confidence BETWEEN 0 AND 1", name="ck_source_listing_field_evidence_confidence_range"),
    )
    op.create_index(
        "ix_source_listing_evidence_listing_field",
        "source_listing_field_evidence",
        ["source_listing_id", "field_name"],
    )


def downgrade() -> None:
    op.drop_index("ix_source_listing_evidence_listing_field", table_name="source_listing_field_evidence")
    op.drop_table("source_listing_field_evidence")
    op.drop_constraint("ck_source_listings_price_status_valid", "source_listings", type_="check")
    op.drop_constraint("ck_source_listings_seller_type_valid", "source_listings", type_="check")
    for name in [
        "payment_terms", "delivery_date", "contract_end_date", "price_note", "price_status",
        "convertible_options", "price_per_m2", "vacate_date", "occupancy", "ownership_kind",
        "deed_scope", "is_divided", "ownership_dang", "document_note", "document_type",
        "custom_amenities", "amenities", "is_corner", "direction", "build_year", "total_units",
        "total_floors", "floor", "rooms", "built_area_m2", "land_area_m2", "location_url",
        "location_raw", "city_name", "province_name", "seller_type",
    ]:
        op.drop_column("source_listings", name)
