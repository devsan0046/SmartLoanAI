from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, model_validator

DocumentType = Literal[
    "PAN",
    "AADHAAR",
    "SALARY_SLIP",
    "BANK_STATEMENT",
    "EMPLOYMENT_PROOF",
    "PROPERTY_DOCUMENT",
]

review_status: str | None = None


class CustomerCreate(BaseModel):
    full_name: str = Field(min_length=3, max_length=100)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=15)


class CustomerResponse(BaseModel):
    customer_id: int
    full_name: str
    email: EmailStr
    phone: str | None = None

    model_config = {"from_attributes": True}


class LoanApplicationCreate(BaseModel):
    loan_type: Literal["SINGLE", "JOINT"]
    applicant_ids: list[int] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_applicants(self):
        if len(self.applicant_ids) != len(set(self.applicant_ids)):
            raise ValueError("Duplicate applicant IDs are not allowed")

        if self.loan_type == "SINGLE" and len(self.applicant_ids) != 1:
            raise ValueError("SINGLE loan requires exactly one applicant")

        if self.loan_type == "JOINT" and len(self.applicant_ids) < 2:
            raise ValueError("JOINT loan requires at least two applicants")

        return self


class LoanApplicationResponse(BaseModel):
    application_id: int
    joint_id: str | None = None
    loan_type: str
    status: str
    applicant_ids: list[int]


class LoanApplicationListResponse(BaseModel):
    applications: list[LoanApplicationResponse]


class DocumentResponse(BaseModel):
    document_id: int
    document_group_id: str
    application_id: int
    customer_id: int | None
    document_type: str
    document_period: str | None
    file_name: str
    file_format: str
    file_size: int
    version: int
    status: str


class DocumentListResponse(BaseModel):
    application_id: int
    documents: list[DocumentResponse]


class DocumentReviewCreate(BaseModel):
    review_status: Literal["ACCEPTED", "REJECTED", "NEEDS_CORRECTION"]
    review_comment: str | None = Field(default=None, max_length=500)
    reviewed_by: str = Field(min_length=3, max_length=100)

    @model_validator(mode="after")
    def validate_review_comment(self):
        if (
            self.review_status in ["REJECTED", "NEEDS_CORRECTION"]
            and not (self.review_comment or "").strip()
        ):
            raise ValueError("A review comment is required for rejection or correction")
        return self


class DocumentReviewResponse(BaseModel):
    review_id: int
    document_id: int
    review_status: str
    review_comment: str | None
    reviewed_by: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DocumentReviewListResponse(BaseModel):
    document_id: int
    reviews: list[DocumentReviewResponse]


class DocumentComparisonResultResponse(BaseModel):
    comparison_result_id: int
    comparison_run_id: int
    source_document_a_id: int
    source_document_b_id: int
    field_name: str
    value_a: str | None
    value_b: str | None
    normalized_value_a: str | None
    normalized_value_b: str | None
    rule_code: str
    comparison_status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DocumentComparisonRunResponse(BaseModel):
    comparison_run_id: int
    application_id: int
    customer_id: int
    run_status: str
    created_at: datetime
    results: list[DocumentComparisonResultResponse] = []

    model_config = {"from_attributes": True}


class DocumentComparisonExecuteResponse(BaseModel):
    application_id: int
    applicant_results: dict[int, str]


class DocumentComparisonHistoryResponse(BaseModel):
    application_id: int
    runs: list[DocumentComparisonRunResponse]
