"""add curated city neighborhoods and personal listing pins

Revision ID: 0012
Revises: 0011
"""

import json
from pathlib import Path

import sqlalchemy as sa

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def _neighborhoods() -> list[dict]:
    data_path = Path(__file__).resolve().parents[1] / "data" / "mashhad_neighborhoods.json"
    return json.loads(data_path.read_text(encoding="utf-8"))["items"]


def upgrade() -> None:
    op.create_table(
        "neighborhoods",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "city_id", sa.Integer(), sa.ForeignKey("cities.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("name_normalized", sa.String(80), nullable=False),
        sa.Column("municipal_region", sa.Integer(), nullable=True),
        sa.UniqueConstraint(
            "city_id",
            "name_normalized",
            "municipal_region",
            name="uq_neighborhoods_city_name_region",
        ),
    )
    op.create_index("ix_neighborhoods_city_id", "neighborhoods", ["city_id"])
    op.create_index("ix_neighborhoods_name_normalized", "neighborhoods", ["name_normalized"])

    bind = op.get_bind()
    city_id = bind.execute(
        sa.text("SELECT id FROM cities WHERE name = :name"), {"name": "مشهد"}
    ).scalar_one_or_none()
    if city_id is not None:

        def normalize(value: str) -> str:
            return " ".join(
                value.replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ").split()
            ).lower()

        rows = []
        seen = set()
        for item in _neighborhoods():
            key = normalize(item["name"])
            identity = (key, item["municipal_region"])
            if key and identity not in seen:
                seen.add(identity)
                rows.append(
                    {
                        "city_id": city_id,
                        "name": item["name"],
                        "name_normalized": key,
                        "municipal_region": item["municipal_region"],
                    }
                )
        if rows:
            op.bulk_insert(
                sa.table(
                    "neighborhoods",
                    sa.column("city_id", sa.Integer()),
                    sa.column("name", sa.String()),
                    sa.column("name_normalized", sa.String()),
                    sa.column("municipal_region", sa.Integer()),
                ),
                rows,
            )

    op.create_table(
        "listing_inbox_pins",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agency_id", sa.Uuid(), nullable=False),
        sa.Column("listing_inbox_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["agency_id", "listing_inbox_id"],
            ["listing_inbox.agency_id", "listing_inbox.id"],
            ondelete="CASCADE",
            name="fk_listing_inbox_pins_agency_inbox",
        ),
        sa.ForeignKeyConstraint(
            ["agency_id", "user_id"],
            ["users.agency_id", "users.id"],
            ondelete="CASCADE",
            name="fk_listing_inbox_pins_agency_user",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "agency_id", "listing_inbox_id", "user_id", name="uq_listing_inbox_pins_user_listing"
        ),
    )
    op.create_index("ix_listing_inbox_pins_agency_id", "listing_inbox_pins", ["agency_id"])
    op.create_index(
        "ix_listing_inbox_pins_user_created",
        "listing_inbox_pins",
        ["agency_id", "user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_listing_inbox_pins_user_created", table_name="listing_inbox_pins")
    op.drop_index("ix_listing_inbox_pins_agency_id", table_name="listing_inbox_pins")
    op.drop_table("listing_inbox_pins")
    op.drop_index("ix_neighborhoods_name_normalized", table_name="neighborhoods")
    op.drop_index("ix_neighborhoods_city_id", table_name="neighborhoods")
    op.drop_table("neighborhoods")
