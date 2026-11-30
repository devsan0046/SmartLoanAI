"""add joint id to loan applications

Revision ID: 08137cb00cd4
Revises: 02952393ce5e
Create Date: 2026-11-26 22:08:11.956676

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '08137cb00cd4'
down_revision: Union[str, Sequence[str], None] = '02952393ce5e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("loan_applications") as batch_op:
        batch_op.add_column(
            sa.Column("joint_id", sa.String(length=30), nullable=True)
        )
        batch_op.create_unique_constraint(
            "uq_loan_applications_joint_id",
            ["joint_id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("loan_applications") as batch_op:
        batch_op.drop_constraint(
            "uq_loan_applications_joint_id",
            type_="unique"
        )
        batch_op.drop_column("joint_id")
