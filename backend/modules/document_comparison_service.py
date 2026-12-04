from datetime import datetime

from sqlalchemy.orm import Session

from backend.database.models import (
    DocumentComparisonResult,
    DocumentComparisonRun,
    DocumentExtraction,
    DocumentExtractionField,
    LoanApplication,
    UploadedDocument,
)

# Each rule defines the two document types and fields being compared.
COMPARISON_RULES = [
    ("PAN", "NAME", "AADHAAR", "NAME", "PERSON_NAME", "EXACT_NORMALIZED_TEXT"),
    ("PAN", "DATE_OF_BIRTH", "AADHAAR", "DATE_OF_BIRTH", "DATE_OF_BIRTH", "EXACT_DATE"),
    (
        "PAN",
        "NAME",
        "SALARY_SLIP",
        "EMPLOYEE_NAME",
        "PERSON_NAME",
        "EXACT_NORMALIZED_TEXT",
    ),
    (
        "PAN",
        "NAME",
        "EMPLOYMENT_PROOF",
        "EMPLOYEE_NAME",
        "PERSON_NAME",
        "EXACT_NORMALIZED_TEXT",
    ),
    (
        "PAN",
        "NAME",
        "BANK_STATEMENT",
        "ACCOUNT_HOLDER",
        "PERSON_NAME",
        "EXACT_NORMALIZED_TEXT",
    ),
    (
        "AADHAAR",
        "NAME",
        "SALARY_SLIP",
        "EMPLOYEE_NAME",
        "PERSON_NAME",
        "EXACT_NORMALIZED_TEXT",
    ),
    (
        "AADHAAR",
        "NAME",
        "EMPLOYMENT_PROOF",
        "EMPLOYEE_NAME",
        "PERSON_NAME",
        "EXACT_NORMALIZED_TEXT",
    ),
    (
        "AADHAAR",
        "NAME",
        "BANK_STATEMENT",
        "ACCOUNT_HOLDER",
        "PERSON_NAME",
        "EXACT_NORMALIZED_TEXT",
    ),
    (
        "SALARY_SLIP",
        "EMPLOYEE_NAME",
        "EMPLOYMENT_PROOF",
        "EMPLOYEE_NAME",
        "PERSON_NAME",
        "EXACT_NORMALIZED_TEXT",
    ),
    (
        "SALARY_SLIP",
        "EMPLOYEE_ID",
        "EMPLOYMENT_PROOF",
        "EMPLOYEE_ID",
        "EMPLOYEE_ID",
        "EXACT_ID",
    ),
    (
        "SALARY_SLIP",
        "EMPLOYER_NAME",
        "EMPLOYMENT_PROOF",
        "EMPLOYER_NAME",
        "EMPLOYER_NAME",
        "EXACT_NORMALIZED_TEXT",
    ),
]


def normalize_text(value: str) -> str:
    """Normalize case and whitespace without fuzzy matching."""
    return " ".join(value.strip().strip(".,:;()[]{}'\"").casefold().split())


def normalize_id(value: str) -> str:
    """Normalize an identifier while preserving its internal characters."""
    return value.strip().upper()


def normalize_date(value: str) -> str | None:
    """Parse only supported, unambiguous date formats."""
    cleaned = value.strip().split(" (")[0].strip()

    for date_format in ("%Y-%m-%d", "%d-%b-%Y", "%d %B %Y"):
        try:
            return datetime.strptime(cleaned, date_format).date().isoformat()
        except ValueError:
            continue

    return None


def compare_values(value_a: str | None, value_b: str | None, rule_code: str):
    """Return normalized values and a deterministic comparison status."""
    if not value_a or not value_b:
        return None, None, "MISSING_VALUE"

    if rule_code == "EXACT_DATE":
        normalized_a = normalize_date(value_a)
        normalized_b = normalize_date(value_b)

        if normalized_a is None or normalized_b is None:
            return normalized_a, normalized_b, "INVALID_FORMAT"

    elif rule_code == "EXACT_ID":
        normalized_a = normalize_id(value_a)
        normalized_b = normalize_id(value_b)

    else:
        normalized_a = normalize_text(value_a)
        normalized_b = normalize_text(value_b)

    status = "MATCH" if normalized_a == normalized_b else "MISMATCH"
    return normalized_a, normalized_b, status


def get_latest_extraction_fields(db: Session, document_id: int):
    """Get fields from the latest usable extraction for a document."""
    extraction = (
        db.query(DocumentExtraction)
        .filter(DocumentExtraction.document_id == document_id)
        .filter(
            DocumentExtraction.extraction_status.in_(
                {"EXTRACTED", "PARTIAL"}
            )
        )
        .order_by(DocumentExtraction.extraction_id.desc())
        .first()
    )

    if extraction is None:
        return None

    fields = (
        db.query(DocumentExtractionField)
        .filter(DocumentExtractionField.extraction_id == extraction.extraction_id)
        .all()
    )

    return {field.field_name: field.field_value for field in fields}


def compare_applicant_documents(
    db: Session,
    application_id: int,
    customer_id: int,
) -> str:
    """Compare eligible documents for one applicant and persist the results."""
    documents = (
        db.query(UploadedDocument)
        .filter(
            UploadedDocument.application_id == application_id,
            UploadedDocument.customer_id == customer_id,
            UploadedDocument.status != "SUPERSEDED",
        )
        .all()
    )

    documents_by_type = {}
    for document in documents:
        documents_by_type.setdefault(document.document_type, []).append(document)

    extraction_cache = {}
    run = DocumentComparisonRun(
        application_id=application_id,
        customer_id=customer_id,
        run_status="IN_PROGRESS",
    )
    db.add(run)
    db.flush()

    compared_pairs = 0
    has_missing_evidence = False
    needs_review = False

    for (
        type_a,
        field_a,
        type_b,
        field_b,
        canonical_field,
        rule_code,
    ) in COMPARISON_RULES:
        docs_a = documents_by_type.get(type_a, [])
        docs_b = documents_by_type.get(type_b, [])

        if not docs_a or not docs_b:
            continue

        # Each active document of a type is compared with the relevant
        # document(s) of the other type. This supports multiple salary slips.
        for document_a in docs_a:
            for document_b in docs_b:
                if document_a.document_id not in extraction_cache:
                    extraction_cache[document_a.document_id] = (
                        get_latest_extraction_fields(db, document_a.document_id)
                    )

                if document_b.document_id not in extraction_cache:
                    extraction_cache[document_b.document_id] = (
                        get_latest_extraction_fields(db, document_b.document_id)
                    )

                fields_a = extraction_cache[document_a.document_id]
                fields_b = extraction_cache[document_b.document_id]

                if fields_a is None or fields_b is None:
                    has_missing_evidence = True

                value_a = fields_a.get(field_a) if fields_a else None
                value_b = fields_b.get(field_b) if fields_b else None

                normalized_a, normalized_b, status = compare_values(
                    value_a,
                    value_b,
                    rule_code,
                )

                result = DocumentComparisonResult(
                    comparison_run_id=run.comparison_run_id,
                    source_document_a_id=document_a.document_id,
                    source_document_b_id=document_b.document_id,
                    field_name=canonical_field,
                    value_a=value_a,
                    value_b=value_b,
                    normalized_value_a=normalized_a,
                    normalized_value_b=normalized_b,
                    rule_code=rule_code,
                    comparison_status=status,
                )
                db.add(result)
                compared_pairs += 1

                if status in {"MISMATCH", "INVALID_FORMAT"}:
                    needs_review = True
                elif status == "MISSING_VALUE":
                    has_missing_evidence = True

    if needs_review:
        run.run_status = "NEEDS_REVIEW"
    elif has_missing_evidence or compared_pairs == 0:
        run.run_status = "PARTIAL"
    else:
        run.run_status = "COMPLETED"

    return run.run_status


def compare_application_documents(db: Session, application_id: int):
    """Run document comparisons separately for every application applicant."""
    application = (
        db.query(LoanApplication)
        .filter(LoanApplication.application_id == application_id)
        .first()
    )

    if application is None:
        raise ValueError(f"Loan application {application_id} not found")

    results = {}

    try:
        for applicant in application.applicants:
            results[applicant.customer_id] = compare_applicant_documents(
                db,
                application_id,
                applicant.customer_id,
            )

        db.commit()
        return {
            "application_id": application_id,
            "applicant_results": results,
        }

    except Exception:
        db.rollback()
        raise
