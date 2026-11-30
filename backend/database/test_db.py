
from backend.database.connection import SessionLocal
from backend.database.models import Customer

# Create database session
db = SessionLocal()

# try:
#     # Create a dummy customer
#     customer = Customer(
#         full_name="Rahul Sharma",
#         email="rahul@example.com",
#         phone="9876543210"
#     )

#     # Insert customer
#     db.add(customer)
#     db.commit()

#     print("Customer inserted successfully!")
#     print("Customer ID:", customer.customer_id)

# except Exception as error:
#     db.rollback()
#     print("Error:", error)

# finally:
#     db.close()

from backend.database.connection import SessionLocal
from backend.database.models import Customer

db = SessionLocal()

try:
    customers = db.query(Customer).all()

    for customer in customers:
        print("Customer ID:", customer.customer_id)
        print("Name:", customer.full_name)
        print("Email:", customer.email)
        print("Phone:", customer.phone)
        print("----------------------")

finally:
    db.close()
