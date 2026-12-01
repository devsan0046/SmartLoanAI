from sqlalchemy.orm import Session

from backend.database.models import LoanApplication, UploadedDocument

REQUIRED_DOCUMENTS = [
    "PAN",
    "AADHAAR",
    "SALARY_SLIP",
    "BANK_STATEMENT",
    "EMPLOYMENT_PROOF",
]


def get_document_completeness(db: Session, application_id: int):
    # 1. Find the loan application
    application = (
        db.query(LoanApplication).filter_by(application_id=application_id).first()
    )

    if not application:
        raise LookupError("Loan application not found")

    # 2. Get active documents for this application
    documents = (
        db.query(UploadedDocument)
        .filter(
            UploadedDocument.application_id == application_id,
            UploadedDocument.status != "SUPERSEDED",
        )
        .all()
    )

    # 3. Check required documents for every applicant
    applicant_results = []

    for applicant in application.applicants:
        uploaded_types = {
            document.document_type
            for document in documents
            if document.customer_id == applicant.customer_id
        }

        missing_documents = [
            doc_type
            for doc_type in REQUIRED_DOCUMENTS
            if doc_type not in uploaded_types
        ]

        applicant_results.append(
            {
                "customer_id": applicant.customer_id,
                "missing_documents": missing_documents,
            }
        )

    # 4. Overall application completeness
    is_complete = all(
        len(applicant["missing_documents"]) == 0 for applicant in applicant_results
    )

    return {
        "application_id": application_id,
        "is_complete": is_complete,
        "applicants": applicant_results,
    }
