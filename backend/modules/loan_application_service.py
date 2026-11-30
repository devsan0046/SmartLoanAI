from sqlalchemy.orm import Session

from backend.database.models import Customer, LoanApplication, ApplicationStatusHistory
from backend.api.schemas import LoanApplicationCreate


def create_loan_application(
    db: Session,
    application_data: LoanApplicationCreate
):
    # Fetch applicants from the database
    customers = db.query(Customer).filter(
        Customer.customer_id.in_(application_data.applicant_ids)
    ).all()

    # Validate that all applicants exist
    if len(customers) != len(application_data.applicant_ids):
        raise LookupError("One or more applicants were not found")

    # Preserve the applicant order from the request
    customers_by_id = {
        customer.customer_id: customer for customer in customers
    }

    applicants = [
        customers_by_id[customer_id]
        for customer_id in application_data.applicant_ids
    ]

    try:
        # Create loan application
        application = LoanApplication(
            loan_type=application_data.loan_type,
            status="DRAFT"
        )

        application.applicants.extend(applicants)

        db.add(application)
        db.flush()
        db.add(
            ApplicationStatusHistory(
                application_id=application.application_id,
                previous_status=None,
                new_status="DRAFT",
                reason="Application created"
            )
        )
        # Generate Joint ID only for joint loans
        if application_data.loan_type == "JOINT":
            application.joint_id = (
                f"JNT-{application.application_id:06d}"
            )

        db.commit()
        db.refresh(application)

        return {
            "application_id": application.application_id,
            "joint_id": application.joint_id,
            "loan_type": application.loan_type,
            "status": application.status,
            "applicant_ids": [
                applicant.customer_id
                for applicant in application.applicants
            ]
        }

    except Exception:
        db.rollback()
        raise

def get_loan_applications(db: Session):
    applications = db.query(LoanApplication).all()

    return {
        "applications": [
            {
                "application_id": application.application_id,
                "joint_id": application.joint_id,
                "loan_type": application.loan_type,
                "status": application.status,
                "applicant_ids": [
                    applicant.customer_id
                    for applicant in application.applicants
                ]
            }
            for application in applications
        ]
    }
def get_loan_application(db: Session, application_id: int):
    application = db.query(LoanApplication).filter(
        LoanApplication.application_id == application_id
    ).first()

    if not application:
        return None

    return {
        "application_id": application.application_id,
        "joint_id": application.joint_id,
        "loan_type": application.loan_type,
        "status": application.status,
        "applicant_ids": [
            applicant.customer_id
            for applicant in application.applicants
        ]
    }
def update_loan_application(
    db: Session,
    application_id: int,
    application_data: LoanApplicationCreate
):
    application = db.query(LoanApplication).filter(
        LoanApplication.application_id == application_id
    ).first()

    if not application:
        raise LookupError("Loan application not found")

    if application.status != "DRAFT":
        raise ValueError("Only DRAFT applications can be updated")

    customers = db.query(Customer).filter(
        Customer.customer_id.in_(application_data.applicant_ids)
    ).all()

    if len(customers) != len(application_data.applicant_ids):
        raise LookupError("One or more applicants were not found")

    customers_by_id = {
        customer.customer_id: customer for customer in customers
    }

    applicants = [
        customers_by_id[customer_id]
        for customer_id in application_data.applicant_ids
    ]

    try:
        application.loan_type = application_data.loan_type
        application.applicants = applicants

        if application.loan_type == "JOINT" and not application.joint_id:
            application.joint_id = (
                f"JNT-{application.application_id:06d}"
            )

        elif application.loan_type == "SINGLE":
            application.joint_id = None

        db.commit()
        db.refresh(application)

        return {
            "application_id": application.application_id,
            "joint_id": application.joint_id,
            "loan_type": application.loan_type,
            "status": application.status,
            "applicant_ids": [
                applicant.customer_id
                for applicant in application.applicants
            ]
        }

    except Exception:
        db.rollback()
        raise

def cancel_loan_application(db: Session, application_id: int):
    application = db.query(LoanApplication).filter(
        LoanApplication.application_id == application_id
    ).first()

    if not application:
        raise LookupError("Loan application not found")

    if application.status in ["APPROVED", "REJECTED", "DISBURSED", "CANCELLED"]:
        raise ValueError(
            "This application cannot be cancelled"
        )

    application.status = "CANCELLED"

    try:
        previous_status = application.status

        application.status = "CANCELLED"

        db.add(
            ApplicationStatusHistory(
                application_id=application.application_id,
                previous_status=previous_status,
                new_status="CANCELLED",
                reason="Application cancelled"
            )
        )

        db.commit()
        db.refresh(application)

        return application

    except Exception:
        db.rollback()
        raise

def submit_loan_application(db: Session, application_id: int):
    application = db.query(LoanApplication).filter(
        LoanApplication.application_id == application_id
    ).first()

    if not application:
        raise LookupError("Loan application not found")

    if application.status != "DRAFT":
        raise ValueError("Only DRAFT applications can be submitted")

    if not application.applicants:
        raise ValueError("Application must have at least one applicant")

    try:
        previous_status = application.status
        application.status = "SUBMITTED"

        db.add(
            ApplicationStatusHistory(
                application_id=application.application_id,
                previous_status=previous_status,
                new_status="SUBMITTED",
                reason="Application submitted"
            )
        )

        db.commit()
        db.refresh(application)

        return {
            "application_id": application.application_id,
            "status": application.status,
            "message": "Application submitted successfully"
        }

    except Exception:
        db.rollback()
        raise