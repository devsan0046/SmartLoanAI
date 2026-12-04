"""add document group id

Revision ID: 7407daa2c9c0
Revises: 4946bf983ec9
Create Date: 2026-11-27 13:54:19.232960

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7407daa2c9c0"
down_revision: str | Sequence[str] | None = "4946bf983ec9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("uploaded_documents") as batch_op:
        batch_op.add_column(
            sa.Column("document_group_id", sa.String(length=36), nullable=False)
        )

    op.create_index(
        "ix_uploaded_documents_document_group_id",
        "uploaded_documents",
        ["document_group_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_uploaded_documents_document_group_id", table_name="uploaded_documents"
    )

    with op.batch_alter_table("uploaded_documents") as batch_op:
        batch_op.drop_column("document_group_id")
