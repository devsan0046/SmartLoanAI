import pytest

from backend.database.models import (
    Customer,
    DocumentComparisonResult,
    DocumentComparisonRun,
    DocumentExtraction,
    DocumentExtractionField,
    LoanApplication,
    UploadedDocument,
)
from backend.modules import document_comparison_service as comparison_service


def create_application(db, applicant_names=("Rahul Sharma",)):
    applicants = []

    for index, name in enumerate(applicant_names):
        applicant = Customer(
            full_name=name,
            email=f"applicant{index}@example.com",
            phone="9876543210",
        )
        db.add(applicant)
        applicants.append(applicant)

    db.flush()

    application = LoanApplication(
        loan_type="SINGLE" if len(applicants) == 1 else "JOINT",
        applicants=applicants,
    )
    db.add(application)
    db.flush()

    return application, applicants


def add_document(db, application, customer, document_type, extractions):
    document = UploadedDocument(
        document_group_id=(
            f"group-{document_type}-{customer.customer_id}-{id(extractions)}"
        ),
        application_id=application.application_id,
        customer_id=customer.customer_id,
        document_type=document_type,
        file_name=f"{document_type.lower()}.pdf",
        file_path=f"synthetic/{document_type.lower()}.pdf",
        file_format="PDF",
        file_size=100,
        version=1,
        status="UPLOADED",
    )
    db.add(document)
    db.flush()

    for fields in extractions:
        extraction = DocumentExtraction(
            document_id=document.document_id,
            extraction_status="EXTRACTED",
            extraction_method="TEST",
        )
        db.add(extraction)
        db.flush()

        for field_name, field_value in fields.items():
            db.add(
                DocumentExtractionField(
                    extraction_id=extraction.extraction_id,
                    field_name=field_name,
                    field_value=field_value,
                )
            )

    db.flush()
    return document


def get_results(db):
    return db.query(DocumentComparisonResult).all()


def test_matching_pan_and_aadhaar_documents(db_session):
    application, applicants = create_application(db_session)
    applicant = applicants[0]

    add_document(
        db_session,
        application,
        applicant,
        "PAN",
        [
            {
                "NAME": "Rahul Sharma",
                "DATE_OF_BIRTH": "15-Aug-1990",
            }
        ],
    )
    add_document(
        db_session,
        application,
        applicant,
        "AADHAAR",
        [
            {
                "NAME": "  RAHUL   SHARMA ",
                "DATE_OF_BIRTH": "1990-08-15",
            }
        ],
    )

    result = comparison_service.compare_application_documents(
        db_session, application.application_id
    )

    assert result["applicant_results"][applicant.customer_id] == "COMPLETED"

    comparisons = get_results(db_session)
    assert len(comparisons) == 2
    assert all(item.comparison_status == "MATCH" for item in comparisons)


def test_name_mismatch_requires_human_review(db_session):
    application, applicants = create_application(db_session)
    applicant = applicants[0]

    add_document(
        db_session,
        application,
        applicant,
        "PAN",
        [{"NAME": "Rahul Sharma"}],
    )
    add_document(
        db_session,
        application,
        applicant,
        "AADHAAR",
        [{"NAME": "Amit Sharma"}],
    )

    result = comparison_service.compare_application_documents(
        db_session, application.application_id
    )

    assert result["applicant_results"][applicant.customer_id] == "NEEDS_REVIEW"
    assert get_results(db_session)[0].comparison_status == "MISMATCH"


def test_missing_extracted_field_is_partial(db_session):
    application, applicants = create_application(db_session)
    applicant = applicants[0]

    add_document(
        db_session,
        application,
        applicant,
        "PAN",
        [{"NAME": "Rahul Sharma"}],
    )
    add_document(
        db_session,
        application,
        applicant,
        "AADHAAR",
        [{"DATE_OF_BIRTH": "1990-08-15"}],
    )

    result = comparison_service.compare_application_documents(
        db_session, application.application_id
    )

    assert result["applicant_results"][applicant.customer_id] == "PARTIAL"
    assert get_results(db_session)[0].comparison_status == "MISSING_VALUE"


def test_invalid_date_requires_human_review(db_session):
    application, applicants = create_application(db_session)
    applicant = applicants[0]

    add_document(
        db_session,
        application,
        applicant,
        "PAN",
        [{"DATE_OF_BIRTH": "31-Feb-1990"}],
    )
    add_document(
        db_session,
        application,
        applicant,
        "AADHAAR",
        [{"DATE_OF_BIRTH": "1990-08-15"}],
    )

    result = comparison_service.compare_application_documents(
        db_session, application.application_id
    )

    assert result["applicant_results"][applicant.customer_id] == "NEEDS_REVIEW"

    date_result = (
        db_session.query(DocumentComparisonResult)
        .filter_by(field_name="DATE_OF_BIRTH")
        .one()
    )
    assert date_result.comparison_status == "INVALID_FORMAT"


def test_multiple_salary_slips_compare_with_employment_proof(db_session):
    application, applicants = create_application(db_session)
    applicant = applicants[0]

    salary_fields = {
        "EMPLOYEE_NAME": "Rahul Sharma",
        "EMPLOYEE_ID": "EMP-101",
        "EMPLOYER_NAME": "ABC Technologies",
    }

    add_document(
        db_session,
        application,
        applicant,
        "SALARY_SLIP",
        [salary_fields],
    )
    add_document(
        db_session,
        application,
        applicant,
        "SALARY_SLIP",
        [salary_fields],
    )
    add_document(
        db_session,
        application,
        applicant,
        "EMPLOYMENT_PROOF",
        [salary_fields],
    )

    result = comparison_service.compare_application_documents(
        db_session, application.application_id
    )

    assert result["applicant_results"][applicant.customer_id] == "COMPLETED"

    comparisons = get_results(db_session)
    assert len(comparisons) == 6
    assert all(item.comparison_status == "MATCH" for item in comparisons)


def test_latest_extraction_is_used(db_session):
    application, applicants = create_application(db_session)
    applicant = applicants[0]

    pan_document = add_document(
        db_session,
        application,
        applicant,
        "PAN",
        [
            {
                "NAME": "Old Name",
                "DATE_OF_BIRTH": "15-Aug-1990",
            }
        ],
    )

    add_document(
        db_session,
        application,
        applicant,
        "AADHAAR",
        [
            {
                "NAME": "Rahul Sharma",
                "DATE_OF_BIRTH": "1990-08-15",
            }
        ],
    )

    newer_extraction = DocumentExtraction(
        document_id=pan_document.document_id,
        extraction_status="EXTRACTED",
        extraction_method="TEST",
    )
    db_session.add(newer_extraction)
    db_session.flush()

    db_session.add_all(
        [
            DocumentExtractionField(
                extraction_id=newer_extraction.extraction_id,
                field_name="NAME",
                field_value="Rahul Sharma",
            ),
            DocumentExtractionField(
                extraction_id=newer_extraction.extraction_id,
                field_name="DATE_OF_BIRTH",
                field_value="15-Aug-1990",
            ),
        ]
    )
    db_session.flush()

    result = comparison_service.compare_application_documents(
        db_session, application.application_id
    )

    assert result["applicant_results"][applicant.customer_id] == "COMPLETED"

    comparisons = get_results(db_session)
    assert len(comparisons) == 2
    assert all(item.comparison_status == "MATCH" for item in comparisons)


def test_joint_applicants_are_compared_separately(db_session):
    application, applicants = create_application(
        db_session,
        ("Rahul Sharma", "Amit Verma"),
    )

    applicant_data = [
        (applicants[0], "Rahul Sharma", "15-Aug-1990"),
        (applicants[1], "Amit Verma", "20-May-1992"),
    ]

    for applicant, name, dob in applicant_data:
        add_document(
            db_session,
            application,
            applicant,
            "PAN",
            [
                {
                    "NAME": name,
                    "DATE_OF_BIRTH": dob,
                }
            ],
        )
        add_document(
            db_session,
            application,
            applicant,
            "AADHAAR",
            [
                {
                    "NAME": name,
                    "DATE_OF_BIRTH": dob,
                }
            ],
        )

    result = comparison_service.compare_application_documents(
        db_session, application.application_id
    )

    assert len(result["applicant_results"]) == 2
    assert all(status == "COMPLETED" for status in result["applicant_results"].values())

    runs = db_session.query(DocumentComparisonRun).all()
    assert len(runs) == 2

    comparisons = get_results(db_session)
    assert len(comparisons) == 4

    documents = {
        document.document_id: document
        for document in db_session.query(UploadedDocument).all()
    }
    run_by_id = {run.comparison_run_id: run for run in runs}

    for comparison in comparisons:
        run = run_by_id[comparison.comparison_run_id]
        assert documents[comparison.source_document_a_id].customer_id == run.customer_id
        assert documents[comparison.source_document_b_id].customer_id == run.customer_id


def test_nonexistent_application_raises_error(db_session):
    with pytest.raises(ValueError, match="not found"):
        comparison_service.compare_application_documents(db_session, 9999)


def test_api_executes_document_comparison(client, db_session):
    application, applicants = create_application(db_session)
    applicant = applicants[0]

    add_document(
        db_session,
        application,
        applicant,
        "PAN",
        [{"NAME": "Rahul Sharma", "DATE_OF_BIRTH": "15-Aug-1990"}],
    )
    add_document(
        db_session,
        application,
        applicant,
        "AADHAAR",
        [{"NAME": "Rahul Sharma", "DATE_OF_BIRTH": "1990-08-15"}],
    )

    response = client.post(
        f"/loan-applications/{application.application_id}/document-comparisons"
    )

    assert response.status_code == 200
    result = response.json()

    assert result["application_id"] == application.application_id
    assert result["applicant_results"][str(applicant.customer_id)] == "COMPLETED"


def test_api_returns_document_comparison_history(client, db_session):
    application, applicants = create_application(db_session)
    applicant = applicants[0]

    add_document(
        db_session,
        application,
        applicant,
        "PAN",
        [{"NAME": "Rahul Sharma"}],
    )
    add_document(
        db_session,
        application,
        applicant,
        "AADHAAR",
        [{"NAME": "Rahul Sharma"}],
    )

    client.post(f"/loan-applications/{application.application_id}/document-comparisons")
    print(
        "Runs before GET:",
        db_session.query(DocumentComparisonRun)
        .filter_by(application_id=application.application_id)
        .count(),
    )
    response = client.get(
        f"/loan-applications/{application.application_id}/document-comparisons"
    )

    assert response.status_code == 200
    result = response.json()

    assert result["application_id"] == application.application_id
    assert len(result["runs"]) == 1
    assert len(result["runs"][0]["results"]) == 2
    assert result["runs"][0]["run_status"] == "PARTIAL"


def test_api_returns_404_for_missing_application(client):
    post_response = client.post("/loan-applications/9999/document-comparisons")
    get_response = client.get("/loan-applications/9999/document-comparisons")

    assert post_response.status_code == 404
    assert get_response.status_code == 404


def test_api_returns_empty_comparison_history(client, db_session):
    application, _ = create_application(db_session)

    response = client.get(
        f"/loan-applications/{application.application_id}/document-comparisons"
    )

    assert response.status_code == 200
    assert response.json() == {
        "application_id": application.application_id,
        "runs": [],
    }


def test_api_keeps_joint_applicant_comparisons_isolated(client, db_session):
    application, applicants = create_application(
        db_session,
        ("Rahul Sharma", "Amit Verma"),
    )

    applicant_data = [
        (applicants[0], "Rahul Sharma", "15-Aug-1990"),
        (applicants[1], "Amit Verma", "20-May-1992"),
    ]

    for applicant, name, dob in applicant_data:
        add_document(
            db_session,
            application,
            applicant,
            "PAN",
            [{"NAME": name, "DATE_OF_BIRTH": dob}],
        )
        add_document(
            db_session,
            application,
            applicant,
            "AADHAAR",
            [{"NAME": name, "DATE_OF_BIRTH": dob}],
        )

    execute_response = client.post(
        f"/loan-applications/{application.application_id}/document-comparisons"
    )

    assert execute_response.status_code == 200
    assert len(execute_response.json()["applicant_results"]) == 2

    history_response = client.get(
        f"/loan-applications/{application.application_id}/document-comparisons"
    )

    assert history_response.status_code == 200

    runs = history_response.json()["runs"]
    assert len(runs) == 2

    documents = {
        document.document_id: document
        for document in db_session.query(UploadedDocument).all()
    }

    for run in runs:
        assert len(run["results"]) == 2

        for comparison in run["results"]:
            document_a = documents[comparison["source_document_a_id"]]
            document_b = documents[comparison["source_document_b_id"]]

            assert document_a.customer_id == run["customer_id"]
            assert document_b.customer_id == run["customer_id"]
