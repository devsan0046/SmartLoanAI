from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from backend.database.models import (
    LoanApplication,
    Customer,
    UploadedDocument,
    DocumentReview
)

BASE_DIR = Path(__file__).resolve().parents[2]
DOCUMENT_DIR = BASE_DIR / "storage" / "documents"


def save_document(
    db: Session,
    application_id: int,
    customer_id: int | None,
    document_type: str,
    document_period: str | None,
    file_name: str,
    file_format: str,
    file_size: int,
    file_content: bytes,
    document_group_id: str | None = None
):
    application = db.query(LoanApplication).filter_by(
        application_id=application_id
    ).first()

    if not application:
        raise LookupError("Loan application not found")

    if application.status not in ["DRAFT", "SUBMITTED"]:
        raise ValueError("Documents cannot be uploaded at this application stage")

    # Property documents belong to the application.
    if document_type == "PROPERTY_DOCUMENT":
        if customer_id is not None:
            raise ValueError("Property documents must not have a customer ID")
    else:
        if customer_id is None:
            raise ValueError("Applicant ID is required for this document")

        customer = db.query(Customer).filter_by(
            customer_id=customer_id
        ).first()

        if not customer or customer not in application.applicants:
            raise ValueError("Customer is not an applicant in this application")

    # Handle document versions
    previous = None

    if document_group_id:
        previous = db.query(UploadedDocument).filter_by(
            document_group_id=document_group_id,
            application_id=application_id
        ).order_by(UploadedDocument.version.desc()).first()

        if not previous:
            raise LookupError("Document group not found")

        if (
            previous.customer_id != customer_id
            or previous.document_type != document_type
            or previous.document_period != document_period
        ):
            raise ValueError("Replacement details must match the original document")

        if previous.status == "SUPERSEDED":
            raise ValueError("This document has already been replaced")

        version = previous.version + 1

    else:
        document_group_id = str(uuid4())
        version = 1

    DOCUMENT_DIR.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid4()}.{file_format}"
    file_path = DOCUMENT_DIR / stored_name

    try:
        file_path.write_bytes(file_content)

        document = UploadedDocument(
            document_group_id=document_group_id,
            application_id=application_id,
            customer_id=customer_id,
            document_type=document_type,
            document_period=document_period,
            file_name=file_name,
            file_path=str(file_path),
            file_format=file_format,
            file_size=file_size,
            version=version,
            status="UPLOADED"
        )

        if previous:
            previous.status = "SUPERSEDED"

        db.add(document)
        db.commit()
        db.refresh(document)

        return document

    except Exception:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise

    except Exception:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise


def get_application_documents(db: Session, application_id: int):
    application = db.query(LoanApplication).filter_by(
        application_id=application_id
    ).first()

    if not application:
        raise LookupError("Loan application not found")

    documents = db.query(UploadedDocument).filter_by(
        application_id=application_id
    ).order_by(
        UploadedDocument.document_group_id,
        UploadedDocument.version
    ).all()

    # Get review history for these documents
    document_ids = [doc.document_id for doc in documents]

    reviews = db.query(DocumentReview).filter(
        DocumentReview.document_id.in_(document_ids)
    ).order_by(
        DocumentReview.created_at.desc(),
        DocumentReview.review_id.desc()
    ).all() if document_ids else []

    # Keep only the latest review for each document
    latest_reviews = {}

    for review in reviews:
        if review.document_id not in latest_reviews:
            latest_reviews[review.document_id] = review.review_status

    return {
        "application_id": application_id,
        "documents": [
            {
                "document_id": doc.document_id,
                "document_group_id": doc.document_group_id,
                "application_id": doc.application_id,
                "customer_id": doc.customer_id,
                "document_type": doc.document_type,
                "document_period": doc.document_period,
                "file_name": doc.file_name,
                "file_format": doc.file_format,
                "file_size": doc.file_size,
                "version": doc.version,
                "status": doc.status,
                "review_status": latest_reviews.get(doc.document_id)
            }
            for doc in documents
        ]
    }

def get_document_file(db: Session, document_id: int):

    document = db.query(UploadedDocument).filter_by(
        document_id=document_id
    ).first()

    if not document:
        raise LookupError("Document not found")

    storage_dir = DOCUMENT_DIR.resolve()
    file_path = Path(document.file_path).resolve()

    # Ensure the file is inside the document storage directory
    if not file_path.is_relative_to(storage_dir):
        raise ValueError("Invalid document path")

    if not file_path.is_file():
        raise LookupError("Document file not found")

    return document, file_path


def review_document(
    db: Session,
    document_id: int,
    review_status: str,
    review_comment: str | None,
    reviewed_by: str
):
    document = db.query(UploadedDocument).filter_by(
        document_id=document_id
    ).first()

    if not document:
        raise LookupError("Document not found")

    if document.status == "SUPERSEDED":
        raise ValueError("Superseded documents cannot be reviewed")
    
    latest_review = db.query(DocumentReview).filter_by(
        document_id=document_id
    ).order_by(
        DocumentReview.created_at.desc(),
        DocumentReview.review_id.desc()
    ).first()

    if latest_review and latest_review.review_status == "ACCEPTED":
        raise ValueError(
            "This document is already accepted and cannot be reviewed again"
        )
    
    review = DocumentReview(
        document_id=document_id,
        review_status=review_status,
        review_comment=review_comment,
        reviewed_by=reviewed_by
    )

    try:
        db.add(review)
        db.commit()
        db.refresh(review)
        return review

    except Exception:
        db.rollback()
        raise


def get_document_reviews(db: Session, document_id: int):
    document = db.query(UploadedDocument).filter_by(
        document_id=document_id
    ).first()

    if not document:
        raise LookupError("Document not found")

    reviews = db.query(DocumentReview).filter_by(
        document_id=document_id
    ).order_by(
        DocumentReview.created_at.desc(),
        DocumentReview.review_id.desc()
    ).all()

    return {
        "document_id": document_id,
        "reviews": reviews
    }
