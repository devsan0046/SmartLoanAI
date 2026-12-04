def create_customer(client, name, email):
    response = client.post(
        "/customers",
        json={
            "full_name": name,
            "email": email,
            "phone": "9876543210",
        },
    )
    assert response.status_code == 201
    return response.json()["customer_id"]


def test_create_single_application(client):
    customer_id = create_customer(client, "Rahul Sharma", "rahul.loan@example.com")

    response = client.post(
        "/loan-applications",
        json={
            "loan_type": "SINGLE",
            "applicant_ids": [customer_id],
        },
    )

    assert response.status_code == 201
    assert response.json()["loan_type"] == "SINGLE"
    assert response.json()["status"] == "DRAFT"
    assert response.json()["joint_id"] is None
    assert response.json()["applicant_ids"] == [customer_id]


def test_create_joint_application(client):
    customer_1 = create_customer(client, "Rahul Sharma", "rahul.joint@example.com")
    customer_2 = create_customer(client, "Priya Sharma", "priya.joint@example.com")

    response = client.post(
        "/loan-applications",
        json={
            "loan_type": "JOINT",
            "applicant_ids": [customer_1, customer_2],
        },
    )

    assert response.status_code == 201
    assert response.json()["loan_type"] == "JOINT"
    assert response.json()["status"] == "DRAFT"
    assert response.json()["joint_id"] is not None
    assert response.json()["applicant_ids"] == [customer_1, customer_2]


def test_application_with_nonexistent_applicant(client):
    response = client.post(
        "/loan-applications",
        json={
            "loan_type": "SINGLE",
            "applicant_ids": [9999],
        },
    )

    assert response.status_code == 404


def test_single_application_with_multiple_applicants(client):
    customer_1 = create_customer(client, "Rahul Sharma", "rahul.multiple@example.com")
    customer_2 = create_customer(client, "Priya Sharma", "priya.multiple@example.com")

    response = client.post(
        "/loan-applications",
        json={
            "loan_type": "SINGLE",
            "applicant_ids": [customer_1, customer_2],
        },
    )

    assert response.status_code == 422


def test_joint_application_with_one_applicant(client):
    customer_id = create_customer(client, "Rahul Sharma", "rahul.one@example.com")

    response = client.post(
        "/loan-applications",
        json={
            "loan_type": "JOINT",
            "applicant_ids": [customer_id],
        },
    )

    assert response.status_code == 422


def create_application(client, loan_type="SINGLE", applicant_count=1):
    applicant_ids = []

    for index in range(applicant_count):
        customer_id = create_customer(
            client,
            f"Applicant {index + 1}",
            f"applicant{index + 1}@example.com",
        )
        applicant_ids.append(customer_id)

    response = client.post(
        "/loan-applications",
        json={
            "loan_type": loan_type,
            "applicant_ids": applicant_ids,
        },
    )

    assert response.status_code == 201
    return response.json()


def test_list_loan_applications(client):
    application = create_application(client)

    response = client.get("/loan-applications")

    assert response.status_code == 200
    assert str(application["application_id"]) in response.text


def test_list_empty_loan_applications(client):
    response = client.get("/loan-applications")

    assert response.status_code == 200


def test_get_loan_application_by_id(client):
    application = create_application(client)
    application_id = application["application_id"]

    response = client.get(f"/loan-applications/{application_id}")

    assert response.status_code == 200
    assert response.json()["application_id"] == application_id


def test_get_nonexistent_loan_application(client):
    response = client.get("/loan-applications/9999")

    assert response.status_code == 404


def test_update_draft_application(client):
    customer_1 = create_customer(client, "Applicant 1", "applicant1@example.com")
    customer_2 = create_customer(client, "Applicant 2", "applicant2@example.com")

    # First create a valid SINGLE application.
    create_response = client.post(
        "/loan-applications",
        json={
            "loan_type": "SINGLE",
            "applicant_ids": [customer_1],
        },
    )

    assert create_response.status_code == 201

    application_id = create_response.json()["application_id"]

    # Update it to a valid JOINT application.
    response = client.put(
        f"/loan-applications/{application_id}",
        json={
            "loan_type": "JOINT",
            "applicant_ids": [customer_1, customer_2],
        },
    )

    assert response.status_code == 200
    assert response.json()["loan_type"] == "JOINT"
    assert response.json()["applicant_ids"] == [customer_1, customer_2]
    assert response.json()["joint_id"] is not None


def test_update_submitted_application(client):
    application = create_application(client)
    application_id = application["application_id"]

    submit_response = client.post(f"/loan-applications/{application_id}/submit")
    assert submit_response.status_code == 200

    response = client.put(
        f"/loan-applications/{application_id}",
        json={
            "loan_type": "SINGLE",
            "applicant_ids": application["applicant_ids"],
        },
    )

    assert response.status_code == 409


def test_update_nonexistent_application(client):
    response = client.put(
        "/loan-applications/9999",
        json={
            "loan_type": "SINGLE",
            "applicant_ids": [1],
        },
    )

    assert response.status_code == 404


def test_cancel_loan_application(client):
    application = create_application(client)
    application_id = application["application_id"]

    response = client.patch(f"/loan-applications/{application_id}/cancel")

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"


def test_cancel_nonexistent_application(client):
    response = client.patch("/loan-applications/9999/cancel")

    assert response.status_code == 404


def test_submit_loan_application(client):
    application = create_application(client)
    application_id = application["application_id"]

    response = client.post(f"/loan-applications/{application_id}/submit")

    assert response.status_code == 200
    assert response.json()["status"] == "SUBMITTED"


def test_submit_already_submitted_application(client):
    application = create_application(client)
    application_id = application["application_id"]

    first_response = client.post(f"/loan-applications/{application_id}/submit")
    second_response = client.post(f"/loan-applications/{application_id}/submit")

    assert first_response.status_code == 200
    assert second_response.status_code == 409
