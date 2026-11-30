from backend.database.connection import SessionLocal
from backend.database.models import Customer, LoanApplication

db = SessionLocal()

# try:
#     customer = db.query(Customer).filter(
#         Customer.email == "rahul@example.com"
#     ).first()

#     if customer:
#         application = LoanApplication(
#             loan_type="SINGLE",
#             status="DRAFT"
#         )

#         customer.applications.append(application)
#         print("Customer:", application.customer.full_name)
#         db.commit()

#         print("Loan application created!")
#         print("Application ID:", application.application_id)
#         print("Customer:", customer.full_name)

#     else:
#         print("Customer not found!")

# except Exception as error:
#     db.rollback()
#     print("Error:", error)

# finally:
#     db.close()


# from backend.database.connection import SessionLocal
# from backend.database.models import LoanApplication

# db = SessionLocal()

# try:
#     application = db.query(LoanApplication).first()

#     if application:
#         print("Application ID:", application.application_id)
#         print("Loan Type:", application.loan_type)
#         print("Customer:", application.customer.full_name)
#         print("Customer ID:", application.customer.customer_id)

# finally:
#     db.close()

from backend.database.connection import SessionLocal
from backend.database.models import Customer, LoanApplication

db = SessionLocal()

try:
    # Find Rahul
    rahul = db.query(Customer).filter_by(
        email="rahul@example.com"
    ).first()

    # Create Priya
    priya = Customer(
        full_name="Priya Sharma",
        email="priya@example.com",
        phone="9876543211"
    )

    # Create a joint loan
    application = LoanApplication(
        loan_type="JOINT",
        status="DRAFT"
    )

    # Associate both customers
    application.applicants.extend([rahul, priya])

    db.add(priya)
    db.add(application)
    db.commit()

    print("Joint loan created successfully!")

    for applicant in application.applicants:
        print(applicant.full_name)

except Exception as error:
    db.rollback()
    print("Error:", error)

finally:
    db.close()