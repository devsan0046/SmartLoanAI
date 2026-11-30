
from backend.database.models import UploadedDocument
from backend.modules.document_completeness_service import (
    get_document_completeness
)
from backend.modules.document_extraction_service import (
    process_document_extraction
)


def run_batch_extraction(db, application_id: int):

    # 1. Check document completeness
    completeness = get_document_completeness(
        db=db,
        application_id=application_id
    )

    if not completeness["is_complete"]:
        return {
            "application_id": application_id,
            "batch_status": "BLOCKED",
            "message": "Required documents are missing",
            "completeness": completeness,
            "results": []
        }

    # 2. Fetch all active documents
    documents = db.query(UploadedDocument).filter(
        UploadedDocument.application_id == application_id,
        UploadedDocument.status != "SUPERSEDED"
    ).order_by(UploadedDocument.document_id).all()

    results = []

    # 3. Process documents sequentially
    for document in documents:
        supported_types = {
            "PAN",
            "AADHAAR",
            "SALARY_SLIP",
            "BANK_STATEMENT",
            "EMPLOYMENT_PROOF",
            "PROPERTY_DOCUMENT"
        }
        if (
            document.document_type not in supported_types
            or document.file_format.lower() != "pdf"
        ):
            results.append({
                "document_id": document.document_id,
                "document_type": document.document_type,
                "status": "SKIPPED",
                "reason": "Extractor not implemented for this document type"
            })
            continue

        try:
            result = process_document_extraction(
                db=db,
                document_id=document.document_id
            )

            results.append({
                "document_id": result["document_id"],
                "document_type": document.document_type,
                "status": result["extraction_status"],
                "extraction_id": result["extraction_id"],
                "extracted_fields": result["extracted_fields"],
                "error_message": result["error_message"]
            })

        except Exception as error:
            results.append({
                "document_id": document.document_id,
                "document_type": document.document_type,
                "status": "FAILED",
                "reason": str(error)[:500]
            })

    # 4. Build summary
    summary = {
        "EXTRACTED": 0,
        "PARTIAL": 0,
        "FAILED": 0,
        "SKIPPED": 0
    }

    for result in results:
        status = result["status"]
        if status in summary:
            summary[status] += 1

    return {
        "application_id": application_id,
        "batch_status": "COMPLETED",
        "total_documents": len(documents),
        "summary": summary,
        "results": results
    }
