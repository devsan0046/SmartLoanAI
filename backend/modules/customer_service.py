from sqlalchemy.orm import Session

from backend.database.models import Customer
from backend.api.schemas import CustomerCreate


def create_customer(db: Session, customer_data: CustomerCreate):

    # Check for duplicate email
    existing_customer = db.query(Customer).filter(
        Customer.email == customer_data.email
    ).first()

    if existing_customer:
        raise ValueError("Email already registered")

    # Create customer
    customer = Customer(
        full_name=customer_data.full_name,
        email=customer_data.email,
        phone=customer_data.phone
    )

    db.add(customer)
    db.commit()
    db.refresh(customer)

    return customer

def get_customer(db: Session, customer_id: int):
    customer = db.query(Customer).filter(
        Customer.customer_id == customer_id
    ).first()

    return customer