import pymupdf
import pytest

from backend.modules import batch_extraction_service, document_service


@pytest.fixture
def extraction_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(document_service, "DOCUMENT_DIR", tmp_path)
    return tmp_path


def create_extraction_customer(client):
    response = client.post(
        "/customers",
        json={
            "full_name": "Extraction Test Customer",
            "email": "extraction@example.com",
            "phone": "9876543210",
        },
    )
    assert response.status_code == 201
    return response.json()["customer_id"]


def create_extraction_application(client):
    customer_id = create_extraction_customer(client)

    response = client.post(
        "/loan-applications",
        json={
            "loan_type": "SINGLE",
            "applicant_ids": [customer_id],
        },
    )
    assert response.status_code == 201

    return response.json()["application_id"], customer_id


def create_pdf(text):
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), text)
    content = pdf.tobytes()
    pdf.close()
    return content


def upload_extraction_document(
    client,
    application_id,
    customer_id,
    document_type,
    content,
    filename="document.pdf",
    content_type="application/pdf",
):
    return client.post(
        f"/loan-applications/{application_id}/documents",
        data={
            "document_type": document_type,
            "customer_id": str(customer_id),
        },
        files={"file": (filename, content, content_type)},
    )


def test_extract_valid_pan_document(client, extraction_storage):
    application_id, customer_id = create_extraction_application(client)

    pdf_content = create_pdf(
        """
        Name
        Rahul Sharma
        Parent / guardian
        Amit Sharma
        PAN / ID reference
        ABCDE1234F
        Date of birth
        15-Aug-1990 (fictional)
        """
    )

    upload = upload_extraction_document(
        client, application_id, customer_id, "PAN", pdf_content
    )
    assert upload.status_code == 200

    document_id = upload.json()["document_id"]

    response = client.post(f"/documents/{document_id}/extract")

    assert response.status_code == 200

    result = response.json()
    assert result["extraction_status"] == "EXTRACTED"
    assert result["extracted_fields"]["NAME"] == "Rahul Sharma"
    assert result["extracted_fields"]["PAN_NUMBER"] == "ABCDE1234F"
    assert result["extracted_fields"]["DATE_OF_BIRTH_FORMAT_VALID"] == "YES"
    assert result["error_message"] is None


def test_extract_partial_pan_document(client, extraction_storage):
    application_id, customer_id = create_extraction_application(client)

    pdf_content = create_pdf(
        """
        Name
        Rahul Sharma
        PAN / ID reference
        ABCDE1234F
        """
    )

    upload = upload_extraction_document(
        client, application_id, customer_id, "PAN", pdf_content
    )
    document_id = upload.json()["document_id"]

    response = client.post(f"/documents/{document_id}/extract")

    assert response.status_code == 200
    assert response.json()["extraction_status"] == "PARTIAL"


def test_extraction_failure_for_invalid_pdf(client, extraction_storage):
    application_id, customer_id = create_extraction_application(client)

    upload = upload_extraction_document(
        client,
        application_id,
        customer_id,
        "PAN",
        b"%PDF-1.4\nThis is not a valid PDF",
    )
    assert upload.status_code == 200

    document_id = upload.json()["document_id"]

    response = client.post(f"/documents/{document_id}/extract")

    assert response.status_code == 200
    assert response.json()["extraction_status"] == "FAILED"
    assert response.json()["error_message"] is not None


def test_extract_nonexistent_document(client):
    response = client.post("/documents/9999/extract")

    assert response.status_code == 404


def test_extract_salary_slip_and_normalize_money(client, extraction_storage):
    application_id, customer_id = create_extraction_application(client)

    pdf_content = create_pdf(
        """
        SALARY SLIP - November 2026
        Employee Name
        Rahul Sharma
        Employer
        ABC Technologies
        Pay Period
        November 2026
        Gross Salary
        INR 60,000.00
        Total Deductions
        INR 5,000.00
        NET SALARY PAYABLE
        INR 55,000.00
        """
    )

    upload = upload_extraction_document(
        client, application_id, customer_id, "SALARY_SLIP", pdf_content
    )
    document_id = upload.json()["document_id"]

    response = client.post(f"/documents/{document_id}/extract")

    assert response.status_code == 200

    fields = response.json()["extracted_fields"]

    assert response.json()["extraction_status"] == "EXTRACTED"
    assert fields["EMPLOYEE_NAME"] == "Rahul Sharma"
    assert fields["GROSS_SALARY"] == "INR 60,000.00"
    assert fields["GROSS_SALARY_NORMALIZED"] == "60000.00"
    assert fields["NET_SALARY_NORMALIZED"] == "55000.00"


def test_batch_extraction_blocked_when_documents_missing(client, extraction_storage):
    application_id, _ = create_extraction_application(client)

    response = client.post(f"/loan-applications/{application_id}/extract-all")

    assert response.status_code == 200
    assert response.json()["batch_status"] == "BLOCKED"
    assert response.json()["results"] == []


def test_batch_extraction_processes_documents_sequentially(
    client, extraction_storage, monkeypatch
):
    application_id, customer_id = create_extraction_application(client)

    document_types = [
        "PAN",
        "AADHAAR",
        "SALARY_SLIP",
        "BANK_STATEMENT",
        "EMPLOYMENT_PROOF",
    ]

    document_ids = []

    for document_type in document_types:
        upload = upload_extraction_document(
            client,
            application_id,
            customer_id,
            document_type,
            b"%PDF-1.4\nSynthetic batch test",
        )
        assert upload.status_code == 200
        document_ids.append(upload.json()["document_id"])

    processed_ids = []

    def mock_extraction(db, document_id):
        processed_ids.append(document_id)

        return {
            "document_id": document_id,
            "extraction_id": document_id,
            "extraction_status": "EXTRACTED",
            "extracted_fields": {"TEST_FIELD": "TEST_VALUE"},
            "error_message": None,
        }

    monkeypatch.setattr(
        batch_extraction_service,
        "process_document_extraction",
        mock_extraction,
    )

    response = client.post(f"/loan-applications/{application_id}/extract-all")

    assert response.status_code == 200

    result = response.json()

    assert result["batch_status"] == "COMPLETED"
    assert result["total_documents"] == 5
    assert result["summary"]["EXTRACTED"] == 5
    assert processed_ids == sorted(document_ids)
