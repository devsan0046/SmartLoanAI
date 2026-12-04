"""add document comparison tables

Revision ID: 353bf8ee2645
Revises: ef370614ca92
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "353bf8ee2645"
down_revision: str | Sequence[str] | None = "ef370614ca92"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "document_comparison_runs",
        sa.Column("comparison_run_id", sa.Integer(), nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("run_status", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["application_id"], ["loan_applications.application_id"]
        ),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.customer_id"]),
        sa.PrimaryKeyConstraint("comparison_run_id"),
    )
    op.create_index(
        "ix_document_comparison_runs_comparison_run_id",
        "document_comparison_runs",
        ["comparison_run_id"],
    )
    op.create_index(
        "ix_document_comparison_runs_application_id",
        "document_comparison_runs",
        ["application_id"],
    )
    op.create_index(
        "ix_document_comparison_runs_customer_id",
        "document_comparison_runs",
        ["customer_id"],
    )

    op.create_table(
        "document_comparison_results",
        sa.Column("comparison_result_id", sa.Integer(), nullable=False),
        sa.Column("comparison_run_id", sa.Integer(), nullable=False),
        sa.Column("source_document_a_id", sa.Integer(), nullable=False),
        sa.Column("source_document_b_id", sa.Integer(), nullable=False),
        sa.Column("field_name", sa.String(length=100), nullable=False),
        sa.Column("value_a", sa.Text(), nullable=True),
        sa.Column("value_b", sa.Text(), nullable=True),
        sa.Column("normalized_value_a", sa.Text(), nullable=True),
        sa.Column("normalized_value_b", sa.Text(), nullable=True),
        sa.Column("rule_code", sa.String(length=100), nullable=False),
        sa.Column("comparison_status", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["comparison_run_id"],
            ["document_comparison_runs.comparison_run_id"],
        ),
        sa.ForeignKeyConstraint(
            ["source_document_a_id"], ["uploaded_documents.document_id"]
        ),
        sa.ForeignKeyConstraint(
            ["source_document_b_id"], ["uploaded_documents.document_id"]
        ),
        sa.PrimaryKeyConstraint("comparison_result_id"),
    )
    op.create_index(
        "ix_document_comparison_results_comparison_result_id",
        "document_comparison_results",
        ["comparison_result_id"],
    )
    op.create_index(
        "ix_document_comparison_results_comparison_run_id",
        "document_comparison_results",
        ["comparison_run_id"],
    )

    op.create_table(
        "document_comparison_reviews",
        sa.Column("review_id", sa.Integer(), nullable=False),
        sa.Column("comparison_result_id", sa.Integer(), nullable=False),
        sa.Column("review_decision", sa.String(length=30), nullable=False),
        sa.Column("review_comment", sa.String(length=500), nullable=True),
        sa.Column("reviewed_by", sa.String(length=100), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["comparison_result_id"],
            ["document_comparison_results.comparison_result_id"],
        ),
        sa.PrimaryKeyConstraint("review_id"),
    )
    op.create_index(
        "ix_document_comparison_reviews_review_id",
        "document_comparison_reviews",
        ["review_id"],
    )
    op.create_index(
        "ix_document_comparison_reviews_comparison_result_id",
        "document_comparison_reviews",
        ["comparison_result_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_document_comparison_reviews_comparison_result_id",
        table_name="document_comparison_reviews",
    )
    op.drop_index(
        "ix_document_comparison_reviews_review_id",
        table_name="document_comparison_reviews",
    )
    op.drop_table("document_comparison_reviews")

    op.drop_index(
        "ix_document_comparison_results_comparison_run_id",
        table_name="document_comparison_results",
    )
    op.drop_index(
        "ix_document_comparison_results_comparison_result_id",
        table_name="document_comparison_results",
    )
    op.drop_table("document_comparison_results")

    op.drop_index(
        "ix_document_comparison_runs_customer_id",
        table_name="document_comparison_runs",
    )
    op.drop_index(
        "ix_document_comparison_runs_application_id",
        table_name="document_comparison_runs",
    )
    op.drop_index(
        "ix_document_comparison_runs_comparison_run_id",
        table_name="document_comparison_runs",
    )
    op.drop_table("document_comparison_runs")
