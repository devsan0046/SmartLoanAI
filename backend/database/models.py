from datetime import UTC, datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Table, Text
from sqlalchemy.orm import relationship

from backend.database.connection import Base

application_applicants = Table(
    "application_applicants",
    Base.metadata,
    Column(
        "application_id",
        Integer,
        ForeignKey("loan_applications.application_id"),
        primary_key=True,
    ),
    Column(
        "customer_id", Integer, ForeignKey("customers.customer_id"), primary_key=True
    ),
)


class Customer(Base):
    __tablename__ = "customers"

    customer_id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    phone = Column(String(15), nullable=True)
    applications = relationship(
        "LoanApplication", secondary=application_applicants, back_populates="applicants"
    )


class LoanApplication(Base):
    __tablename__ = "loan_applications"

    application_id = Column(Integer, primary_key=True, index=True)
    loan_type = Column(String(20), nullable=False)
    status = Column(String(30), default="DRAFT")

    created_at = Column(DateTime, default=lambda: datetime.now(UTC))
    joint_id = Column(String(30), unique=True, nullable=True)
    applicants = relationship(
        "Customer", secondary=application_applicants, back_populates="applications"
    )


class ApplicationStatusHistory(Base):
    __tablename__ = "application_status_history"

    history_id = Column(Integer, primary_key=True, index=True)

    application_id = Column(
        Integer, ForeignKey("loan_applications.application_id"), nullable=False
    )

    previous_status = Column(String(30), nullable=True)
    new_status = Column(String(30), nullable=False)

    changed_at = Column(DateTime, default=lambda: datetime.now(UTC), nullable=False)

    reason = Column(String(255), nullable=True)


class UploadedDocument(Base):
    __tablename__ = "uploaded_documents"

    document_id = Column(Integer, primary_key=True, index=True)
    document_group_id = Column(String(36), nullable=False, index=True)
    application_id = Column(
        Integer, ForeignKey("loan_applications.application_id"), nullable=False
    )

    customer_id = Column(Integer, ForeignKey("customers.customer_id"), nullable=True)

    document_type = Column(String(50), nullable=False)
    document_period = Column(String(30), nullable=True)

    file_name = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_format = Column(String(10), nullable=False)
    file_size = Column(Integer, nullable=False)

    version = Column(Integer, default=1, nullable=False)
    status = Column(String(30), default="UPLOADED")

    uploaded_at = Column(DateTime, default=lambda: datetime.now(UTC), nullable=False)


class DocumentReview(Base):
    __tablename__ = "document_reviews"

    review_id = Column(Integer, primary_key=True, index=True)

    document_id = Column(
        Integer,
        ForeignKey("uploaded_documents.document_id"),
        nullable=False,
        index=True,
    )

    review_status = Column(String(30), nullable=False)

    review_comment = Column(String(500), nullable=True)

    # Temporary reviewer identifier until authentication is implemented
    reviewed_by = Column(String(100), nullable=False)

    created_at = Column(DateTime, default=lambda: datetime.now(UTC), nullable=False)


class DocumentExtraction(Base):
    __tablename__ = "document_extractions"

    extraction_id = Column(Integer, primary_key=True, index=True)

    document_id = Column(
        Integer,
        ForeignKey("uploaded_documents.document_id"),
        nullable=False,
        index=True,
    )

    extraction_status = Column(String(30), nullable=False)

    extraction_method = Column(String(50), nullable=False)

    error_message = Column(String(500), nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(UTC), nullable=False)


class DocumentExtractionField(Base):
    __tablename__ = "document_extraction_fields"

    field_id = Column(Integer, primary_key=True, index=True)

    extraction_id = Column(
        Integer,
        ForeignKey("document_extractions.extraction_id"),
        nullable=False,
        index=True,
    )

    field_name = Column(String(100), nullable=False)

    field_value = Column(Text, nullable=False)

    page_number = Column(Integer, nullable=True)


class DocumentComparisonRun(Base):
    __tablename__ = "document_comparison_runs"

    comparison_run_id = Column(Integer, primary_key=True, index=True)

    application_id = Column(
        Integer,
        ForeignKey("loan_applications.application_id"),
        nullable=False,
        index=True,
    )

    customer_id = Column(
        Integer,
        ForeignKey("customers.customer_id"),
        nullable=False,
        index=True,
    )

    run_status = Column(String(30), nullable=False)

    created_at = Column(
        DateTime,
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


class DocumentComparisonResult(Base):
    __tablename__ = "document_comparison_results"

    comparison_result_id = Column(Integer, primary_key=True, index=True)

    comparison_run_id = Column(
        Integer,
        ForeignKey("document_comparison_runs.comparison_run_id"),
        nullable=False,
        index=True,
    )

    source_document_a_id = Column(
        Integer,
        ForeignKey("uploaded_documents.document_id"),
        nullable=False,
    )

    source_document_b_id = Column(
        Integer,
        ForeignKey("uploaded_documents.document_id"),
        nullable=False,
    )

    field_name = Column(String(100), nullable=False)

    value_a = Column(Text, nullable=True)
    value_b = Column(Text, nullable=True)

    normalized_value_a = Column(Text, nullable=True)
    normalized_value_b = Column(Text, nullable=True)

    rule_code = Column(String(100), nullable=False)

    comparison_status = Column(String(30), nullable=False)

    created_at = Column(
        DateTime,
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


class DocumentComparisonReview(Base):
    __tablename__ = "document_comparison_reviews"

    review_id = Column(Integer, primary_key=True, index=True)

    comparison_result_id = Column(
        Integer,
        ForeignKey("document_comparison_results.comparison_result_id"),
        nullable=False,
        index=True,
    )

    review_decision = Column(String(30), nullable=False)

    review_comment = Column(String(500), nullable=True)

    reviewed_by = Column(String(100), nullable=False)

    reviewed_at = Column(
        DateTime,
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
