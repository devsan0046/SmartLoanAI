"""initial schema

Revision ID: e40c7cdbd5a0
Revises:
Create Date: 2026-11-26 20:30:03.018952

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e40c7cdbd5a0"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=150), nullable=False),
        sa.Column("phone", sa.String(length=15), nullable=True),
        sa.PrimaryKeyConstraint("customer_id"),
        sa.UniqueConstraint("email"),
    )

    op.create_index(
        "ix_customers_customer_id", "customers", ["customer_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_customers_customer_id", table_name="customers")
    op.drop_table("customers")
