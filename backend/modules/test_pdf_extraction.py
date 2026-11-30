
from backend.database.connection import SessionLocal
from backend.database.models import UploadedDocument
from backend.modules.document_extraction_service import extract_pan_fields, extract_pdf_text, extract_pan_fields


db = SessionLocal()

try:
    document = db.query(UploadedDocument).filter_by(
        document_id=2
    ).first()

    if not document:
        raise LookupError("Document not found")

    pages = extract_pdf_text(document.file_path)
    fields = extract_pan_fields(pages)
    print("\n--- Extracted Fields ---")

    for field, value in fields.items():
        print(f"{field}: {value}")
    for page in pages:
        print(f"\n--- Page {page['page_number']} ---")
        print(page["text"])

finally:
    db.close()
