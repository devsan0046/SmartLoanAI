def test_customer_registration(client):
    response = client.post(
        "/customers",
        json={
            "full_name": "Test Customer",
            "email": "test@example.com",
            "phone": "9876543210",
        },
    )

    assert response.status_code == 201
    assert response.json()["full_name"] == "Test Customer"
    assert response.json()["email"] == "test@example.com"


def test_duplicate_customer_email(client):
    customer_data = {
        "full_name": "Test Customer",
        "email": "duplicate@example.com",
        "phone": "9876543210",
    }

    first_response = client.post("/customers", json=customer_data)
    second_response = client.post("/customers", json=customer_data)

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_get_customers(client):
    customer_data = {
        "full_name": "Rahul Sharma",
        "email": "rahul@example.com",
        "phone": "9876543210",
    }

    client.post("/customers", json=customer_data)

    response = client.get("/customers")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["full_name"] == "Rahul Sharma"
    assert response.json()[0]["email"] == "rahul@example.com"


def test_get_customers_empty(client):
    response = client.get("/customers")

    assert response.status_code == 200
    assert response.json() == []


def test_get_customer_by_id(client):
    customer_data = {
        "full_name": "Priya Sharma",
        "email": "priya@example.com",
        "phone": "9876543210",
    }

    create_response = client.post("/customers", json=customer_data)
    customer_id = create_response.json()["customer_id"]

    response = client.get(f"/customers/{customer_id}")

    assert response.status_code == 200
    assert response.json()["customer_id"] == customer_id
    assert response.json()["full_name"] == "Priya Sharma"


def test_get_nonexistent_customer(client):
    response = client.get("/customers/9999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Customer not found"
