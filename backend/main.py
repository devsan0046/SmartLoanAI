from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.api.schemas import (
    CustomerCreate,
    CustomerResponse,
    DocumentComparisonExecuteResponse,
    DocumentComparisonHistoryResponse,
    DocumentListResponse,
    DocumentReviewCreate,
    DocumentReviewListResponse,
    DocumentReviewResponse,
    DocumentType,
    LoanApplicationCreate,
    LoanApplicationListResponse,
    LoanApplicationResponse,
)
from backend.database.connection import get_db
from backend.database.models import (
    Customer,
    DocumentComparisonResult,
    DocumentComparisonRun,
    LoanApplication,
)
from backend.modules.batch_extraction_service import run_batch_extraction
from backend.modules.customer_service import create_customer, get_customer
from backend.modules.document_comparison_service import (
    compare_application_documents,
)
from backend.modules.document_completeness_service import get_document_completeness
from backend.modules.document_extraction_service import process_document_extraction
from backend.modules.document_service import (
    get_application_documents,
    get_document_file,
    get_document_reviews,
    review_document,
    save_document,
)
from backend.modules.loan_application_service import (
    cancel_loan_application,
    create_loan_application,
    get_loan_application,
    get_loan_applications,
    submit_loan_application,
    update_loan_application,
)

app = FastAPI(
    title="SmartLoan AI",
    description="Local Home Loan Automation System",
    version="1.0.0",
)


@app.get("/")
def home():
    return {"message": "Welcome to SmartLoan AI!", "status": "Running"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/customers")
def get_customers(db: Session = Depends(get_db)):

    customers = db.query(Customer).all()

    return [
        {
            "customer_id": customer.customer_id,
            "full_name": customer.full_name,
            "email": customer.email,
        }
        for customer in customers
    ]


@app.post(
    "/customers", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED
)
def register_customer(customer_data: CustomerCreate, db: Session = Depends(get_db)):
    try:
        return create_customer(db, customer_data)

    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))


@app.post(
    "/loan-applications",
    response_model=LoanApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_loan_application(
    application_data: LoanApplicationCreate, db: Session = Depends(get_db)
):
    try:
        return create_loan_application(db, application_data)

    except LookupError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error))


@app.get("/loan-applications", response_model=LoanApplicationListResponse)
def list_loan_applications(db: Session = Depends(get_db)):
    return get_loan_applications(db)


@app.get("/loan-applications/{application_id}", response_model=LoanApplicationResponse)
def get_loan_application_details(application_id: int, db: Session = Depends(get_db)):
    application = get_loan_application(db, application_id)

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Loan application not found"
        )

    return application


@app.get("/customers/{customer_id}", response_model=CustomerResponse)
def get_customer_details(customer_id: int, db: Session = Depends(get_db)):
    customer = get_customer(db, customer_id)

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found"
        )

    return customer


@app.put("/loan-applications/{application_id}", response_model=LoanApplicationResponse)
def update_loan_application_details(
    application_id: int,
    application_data: LoanApplicationCreate,
    db: Session = Depends(get_db),
):
    try:
        return update_loan_application(db, application_id, application_data)

    except LookupError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error))

    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))


@app.patch("/loan-applications/{application_id}/cancel")
def cancel_loan_application_details(application_id: int, db: Session = Depends(get_db)):
    try:
        application = cancel_loan_application(db, application_id)

        return {
            "message": "Loan application cancelled successfully",
            "application_id": application.application_id,
            "status": application.status,
        }

    except LookupError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error))

    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))


@app.post("/loan-applications/{application_id}/submit")
def submit_loan_application_details(application_id: int, db: Session = Depends(get_db)):
    try:
        return submit_loan_application(db, application_id)

    except LookupError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error))

    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))


@app.post("/loan-applications/{application_id}/documents")
async def upload_document(
    application_id: int,
    document_type: DocumentType = Form(...),
    customer_id: int | None = Form(None),
    document_period: str | None = Form(None),
    document_group_id: str | None = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    allowed_formats = {"pdf", "jpg", "jpeg", "png"}
    max_size = 10 * 1024 * 1024

    extension = Path(file.filename or "").suffix.lower().lstrip(".")

    if extension not in allowed_formats:
        raise HTTPException(status_code=400, detail="Unsupported file format")

    content = await file.read(max_size + 1)

    if not content or len(content) > max_size:
        raise HTTPException(
            status_code=400, detail="File is empty or exceeds the 10 MB limit"
        )

    signatures = {
        "pdf": content.startswith(b"%PDF-"),
        "jpg": content.startswith(b"\xff\xd8\xff"),
        "jpeg": content.startswith(b"\xff\xd8\xff"),
        "png": content.startswith(b"\x89PNG\r\n\x1a\n"),
    }

    if not signatures[extension]:
        raise HTTPException(
            status_code=400, detail="File content does not match its extension"
        )

    try:
        document = save_document(
            db=db,
            application_id=application_id,
            customer_id=customer_id,
            document_type=document_type,
            document_period=document_period,
            file_name=file.filename or "document",
            file_format=extension,
            file_size=len(content),
            file_content=content,
            document_group_id=document_group_id,
        )

        return {
            "document_id": document.document_id,
            "document_group_id": document.document_group_id,
            "version": document.version,
            "status": document.status,
            "message": "Document uploaded successfully",
        }

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))

    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))

    finally:
        await file.close()


@app.get(
    "/loan-applications/{application_id}/documents", response_model=DocumentListResponse
)
def list_application_documents(application_id: int, db: Session = Depends(get_db)):
    try:
        return get_application_documents(db, application_id)

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.get("/documents/{document_id}/download")
def download_document(document_id: int, db: Session = Depends(get_db)):
    try:
        document, file_path = get_document_file(db, document_id)

        return FileResponse(
            path=file_path,
            filename=document.file_name,
            media_type="application/octet-stream",
        )

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post(
    "/documents/{document_id}/review",
    response_model=DocumentReviewResponse,
    status_code=201,
)
def review_document_endpoint(
    document_id: int, request: DocumentReviewCreate, db: Session = Depends(get_db)
):
    try:
        return review_document(
            db=db,
            document_id=document_id,
            review_status=request.review_status,
            review_comment=request.review_comment,
            reviewed_by=request.reviewed_by,
        )

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))

    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))


@app.get("/documents/{document_id}/reviews", response_model=DocumentReviewListResponse)
def list_document_reviews(document_id: int, db: Session = Depends(get_db)):
    try:
        return get_document_reviews(db, document_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/documents/{document_id}/extract")
def extract_document(document_id: int, db: Session = Depends(get_db)):
    try:
        return process_document_extraction(db=db, document_id=document_id)

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.get("/loan-applications/{application_id}/document-completeness")
def check_document_completeness(application_id: int, db: Session = Depends(get_db)):
    try:
        return get_document_completeness(db=db, application_id=application_id)

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/loan-applications/{application_id}/extract-all")
def extract_all_documents(application_id: int, db: Session = Depends(get_db)):
    try:
        return run_batch_extraction(db=db, application_id=application_id)

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post(
    "/loan-applications/{application_id}/document-comparisons",
    response_model=DocumentComparisonExecuteResponse,
)
def run_document_comparisons(
    application_id: int,
    db: Session = Depends(get_db),
):
    try:
        return compare_application_documents(
            db=db,
            application_id=application_id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


@app.get(
    "/loan-applications/{application_id}/document-comparisons",
    response_model=DocumentComparisonHistoryResponse,
)
def get_document_comparison_history(
    application_id: int,
    db: Session = Depends(get_db),
):
    application = (
        db.query(LoanApplication)
        .filter(LoanApplication.application_id == application_id)
        .first()
    )

    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Loan application not found",
        )

    runs = (
        db.query(DocumentComparisonRun)
        .filter(DocumentComparisonRun.application_id == application_id)
        .order_by(DocumentComparisonRun.created_at.desc(),
                  DocumentComparisonRun.comparison_run_id.desc())
        .all()
    )

    run_responses = []

    for run in runs:
        results = (
            db.query(DocumentComparisonResult)
            .filter(
                DocumentComparisonResult.comparison_run_id
                == run.comparison_run_id
            )
            .order_by(DocumentComparisonResult.comparison_result_id)
            .all()
        )

        run_data = {
            "comparison_run_id": run.comparison_run_id,
            "application_id": run.application_id,
            "customer_id": run.customer_id,
            "run_status": run.run_status,
            "created_at": run.created_at,
            "results": results,
        }
        run_responses.append(run_data)

    return {
        "application_id": application_id,
        "runs": run_responses,
    }
