import pytest

from backend.modules import document_service


@pytest.fixture
def document_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(document_service, "DOCUMENT_DIR", tmp_path)
    return tmp_path


def create_customer(client):
    response = client.post(
        "/customers",
        json={
            "full_name": "Document Test Customer",
            "email": "document@example.com",
            "phone": "9876543210",
        },
    )
    assert response.status_code == 201
    return response.json()["customer_id"]


def create_application(client):
    customer_id = create_customer(client)

    response = client.post(
        "/loan-applications",
        json={
            "loan_type": "SINGLE",
            "applicant_ids": [customer_id],
        },
    )

    assert response.status_code == 201

    return response.json()["application_id"], customer_id


def upload_pdf(
    client,
    application_id,
    customer_id,
    filename="pan.pdf",
    content=b"%PDF-1.4\nSynthetic test document",
):
    return client.post(
        f"/loan-applications/{application_id}/documents",
        data={
            "document_type": "PAN",
            "customer_id": str(customer_id),
        },
        files={
            "file": (filename, content, "application/pdf"),
        },
    )


def test_upload_valid_pdf(client, document_storage):
    application_id, customer_id = create_application(client)

    response = upload_pdf(client, application_id, customer_id)

    assert response.status_code == 200
    assert response.json()["version"] == 1
    assert response.json()["status"] == "UPLOADED"
    assert len(list(document_storage.iterdir())) == 1


def test_upload_unsupported_file_format(client):
    application_id, customer_id = create_application(client)

    response = client.post(
        f"/loan-applications/{application_id}/documents",
        data={
            "document_type": "PAN",
            "customer_id": str(customer_id),
        },
        files={
            "file": ("pan.txt", b"test content", "text/plain"),
        },
    )

    assert response.status_code == 400


def test_upload_invalid_file_signature(client):
    application_id, customer_id = create_application(client)

    response = upload_pdf(
        client,
        application_id,
        customer_id,
        content=b"This is not a PDF",
    )

    assert response.status_code == 400


def test_upload_empty_file(client):
    application_id, customer_id = create_application(client)

    response = upload_pdf(
        client,
        application_id,
        customer_id,
        content=b"",
    )

    assert response.status_code == 400


def test_upload_file_exceeding_size_limit(client):
    application_id, customer_id = create_application(client)

    large_content = b"%PDF-" + b"x" * (10 * 1024 * 1024)

    response = upload_pdf(
        client,
        application_id,
        customer_id,
        content=large_content,
    )

    assert response.status_code == 400


def test_list_application_documents(client, document_storage):
    application_id, customer_id = create_application(client)

    upload_response = upload_pdf(client, application_id, customer_id)
    assert upload_response.status_code == 200

    response = client.get(f"/loan-applications/{application_id}/documents")

    assert response.status_code == 200
    assert len(response.json()["documents"]) == 1
    assert response.json()["documents"][0]["document_type"] == "PAN"


def test_list_documents_for_nonexistent_application(client):
    response = client.get("/loan-applications/9999/documents")

    assert response.status_code == 404


def test_download_document(client, document_storage):
    application_id, customer_id = create_application(client)

    upload_response = upload_pdf(client, application_id, customer_id)
    document_id = upload_response.json()["document_id"]

    response = client.get(f"/documents/{document_id}/download")

    assert response.status_code == 200
    assert response.content.startswith(b"%PDF-1.4")


def test_download_nonexistent_document(client):
    response = client.get("/documents/9999/download")

    assert response.status_code == 404


def test_replace_document_version(client, document_storage):
    application_id, customer_id = create_application(client)

    first_response = upload_pdf(client, application_id, customer_id)
    assert first_response.status_code == 200

    first_document = first_response.json()

    second_response = client.post(
        f"/loan-applications/{application_id}/documents",
        data={
            "document_type": "PAN",
            "customer_id": str(customer_id),
            "document_group_id": first_document["document_group_id"],
        },
        files={
            "file": (
                "pan_updated.pdf",
                b"%PDF-1.4\nUpdated synthetic document",
                "application/pdf",
            ),
        },
    )

    assert second_response.status_code == 200
    assert second_response.json()["version"] == 2

    documents = client.get(f"/loan-applications/{application_id}/documents").json()[
        "documents"
    ]

    assert len(documents) == 2

    old_document = next(doc for doc in documents if doc["version"] == 1)

    new_document = next(doc for doc in documents if doc["version"] == 2)

    assert old_document["status"] == "SUPERSEDED"
    assert new_document["status"] == "UPLOADED"


def test_upload_to_cancelled_application(client):
    application_id, customer_id = create_application(client)

    cancel_response = client.patch(f"/loan-applications/{application_id}/cancel")
    assert cancel_response.status_code == 200

    response = upload_pdf(client, application_id, customer_id)

    assert response.status_code == 409


def test_upload_to_nonexistent_application(client):
    customer_id = create_customer(client)

    response = upload_pdf(client, 9999, customer_id)

    assert response.status_code == 404


def submit_document_review(
    client,
    document_id,
    review_status="ACCEPTED",
    review_comment=None,
):
    return client.post(
        f"/documents/{document_id}/review",
        json={
            "review_status": review_status,
            "review_comment": review_comment,
            "reviewed_by": "loan_officer_01",
        },
    )


def test_accept_document(client, document_storage):
    application_id, customer_id = create_application(client)
    upload_response = upload_pdf(client, application_id, customer_id)
    document_id = upload_response.json()["document_id"]

    response = submit_document_review(client, document_id)

    assert response.status_code == 201
    assert response.json()["review_status"] == "ACCEPTED"


def test_reject_document_with_comment(client, document_storage):
    application_id, customer_id = create_application(client)
    upload_response = upload_pdf(client, application_id, customer_id)
    document_id = upload_response.json()["document_id"]

    response = submit_document_review(
        client,
        document_id,
        "REJECTED",
        "Document details do not match",
    )

    assert response.status_code == 201
    assert response.json()["review_status"] == "REJECTED"


def test_request_document_correction(client, document_storage):
    application_id, customer_id = create_application(client)
    upload_response = upload_pdf(client, application_id, customer_id)
    document_id = upload_response.json()["document_id"]

    response = submit_document_review(
        client,
        document_id,
        "NEEDS_CORRECTION",
        "Please upload a clearer document",
    )

    assert response.status_code == 201
    assert response.json()["review_status"] == "NEEDS_CORRECTION"


def test_rejection_without_comment_fails(client, document_storage):
    application_id, customer_id = create_application(client)
    upload_response = upload_pdf(client, application_id, customer_id)
    document_id = upload_response.json()["document_id"]

    response = submit_document_review(client, document_id, "REJECTED")

    assert response.status_code == 422


def test_superseded_document_cannot_be_reviewed(client, document_storage):
    application_id, customer_id = create_application(client)

    first = upload_pdf(client, application_id, customer_id)
    first_document_id = first.json()["document_id"]
    group_id = first.json()["document_group_id"]

    client.post(
        f"/loan-applications/{application_id}/documents",
        data={
            "document_type": "PAN",
            "customer_id": str(customer_id),
            "document_group_id": group_id,
        },
        files={
            "file": (
                "pan.pdf",
                b"%PDF-1.4\nReplacement document",
                "application/pdf",
            )
        },
    )

    response = submit_document_review(client, first_document_id)

    assert response.status_code == 409


def test_accepted_document_cannot_be_reviewed_again(client, document_storage):
    application_id, customer_id = create_application(client)
    upload_response = upload_pdf(client, application_id, customer_id)
    document_id = upload_response.json()["document_id"]

    first_review = submit_document_review(client, document_id)
    assert first_review.status_code == 201

    second_review = submit_document_review(client, document_id)

    assert second_review.status_code == 409


def test_get_document_review_history(client, document_storage):
    application_id, customer_id = create_application(client)
    upload_response = upload_pdf(client, application_id, customer_id)
    document_id = upload_response.json()["document_id"]

    submit_document_review(
        client,
        document_id,
        "NEEDS_CORRECTION",
        "Please upload a clearer document",
    )

    response = client.get(f"/documents/{document_id}/reviews")

    assert response.status_code == 200
    assert response.json()["document_id"] == document_id
    assert len(response.json()["reviews"]) == 1


def test_get_reviews_for_nonexistent_document(client):
    response = client.get("/documents/9999/reviews")

    assert response.status_code == 404
