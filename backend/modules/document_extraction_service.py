import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pymupdf
from sqlalchemy.orm import Session

from backend.database.models import (
    DocumentExtraction,
    DocumentExtractionField,
    UploadedDocument,
)


def extract_pdf_text(file_path: str):
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError("PDF file not found")

    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported")

    pages = []

    with pymupdf.open(path) as pdf:
        for page_number, page in enumerate(pdf, start=1):
            text = page.get_text("text").strip()

            pages.append({"page_number": page_number, "text": text})

    return pages


def extract_pan_fields(pages: list[dict]):
    import re

    full_text = "\n".join(page["text"] for page in pages)

    lines = [line.strip() for line in full_text.splitlines() if line.strip()]

    extracted_fields = {}

    field_labels = {
        "NAME": ["Name"],
        "PARENT_NAME": ["Parent / guardian"],
        "PAN_NUMBER": ["PAN / ID reference"],
        "DATE_OF_BIRTH": ["Date of birth"],
    }

    for field_name, labels in field_labels.items():
        for index, line in enumerate(lines):
            if line.lower() in [label.lower() for label in labels]:
                if index + 1 < len(lines):
                    extracted_fields[field_name] = lines[index + 1]
                break

    # Basic date format check, not identity verification
    dob = extracted_fields.get("DATE_OF_BIRTH")

    if dob:
        if not re.fullmatch(r"\d{2}-[A-Za-z]{3}-\d{4} \(fictional\)", dob):
            extracted_fields["DATE_OF_BIRTH_FORMAT_VALID"] = "NO"
        else:
            extracted_fields["DATE_OF_BIRTH_FORMAT_VALID"] = "YES"

    return extracted_fields


def extract_salary_slip_fields(pages: list[dict]):
    full_text = "\n".join(page["text"] for page in pages)

    lines = [line.strip() for line in full_text.splitlines() if line.strip()]

    def value_after(label):
        for index, line in enumerate(lines):
            if line.lower() == label.lower() and index + 1 < len(lines):
                return lines[index + 1]
        return None

    fields = {
        "EMPLOYEE_NAME": value_after("Employee Name"),
        "EMPLOYEE_ID": value_after("Employee ID"),
        "EMPLOYER_NAME": value_after("Employer"),
        "DESIGNATION": value_after("Designation"),
        "DEPARTMENT": value_after("Department"),
        "PAY_PERIOD": value_after("Pay Period"),
        "PAY_DATE": value_after("Pay Date"),
        "BASIC_SALARY": value_after("Basic Salary"),
        "HRA": value_after("House Rent Allowance (HRA)"),
        "CONVEYANCE_ALLOWANCE": value_after("Conveyance Allowance"),
        "SPECIAL_ALLOWANCE": value_after("Special Allowance"),
        "GROSS_SALARY": value_after("Gross Salary"),
        "PF": value_after("Provident Fund (PF)"),
        "PROFESSIONAL_TAX": value_after("Professional Tax"),
        "TDS": value_after("Tax Deducted at Source (TDS)"),
        "OTHER_DEDUCTIONS": value_after("Other Deductions"),
        "TOTAL_DEDUCTIONS": value_after("Total Deductions"),
        "NET_SALARY": value_after("NET SALARY PAYABLE"),
    }

    # Extract month and year from the salary slip heading.
    heading_match = re.search(
        r"SALARY SLIP\s*[-–—]\s*([A-Za-z]+)\s+(\d{4})", full_text, re.IGNORECASE
    )

    if heading_match:
        fields["SALARY_MONTH"] = heading_match.group(1)
        fields["SALARY_YEAR"] = heading_match.group(2)

    # Keep only fields that were actually found.
    return {
        field_name: value for field_name, value in fields.items() if value is not None
    }


def extract_labeled_fields(pages: list[dict], label_map: dict):
    """Extract values appearing on the line immediately after a label."""

    lines = [
        line.strip()
        for page in pages
        for line in page["text"].splitlines()
        if line.strip()
    ]

    extracted = {}

    for field_name, label in label_map.items():
        for index, line in enumerate(lines):
            if line.casefold() == label.casefold():
                if index + 1 < len(lines):
                    extracted[field_name] = lines[index + 1]
                break

    return extracted


def extract_aadhaar_fields(pages: list[dict]):
    return extract_labeled_fields(
        pages,
        {
            "NAME": "Name",
            "DATE_OF_BIRTH": "Date of Birth",
            "AADHAAR_REFERENCE": "Aadhaar Reference",
            "ADDRESS": "Address",
        },
    )


def extract_employment_fields(pages: list[dict]):
    return extract_labeled_fields(
        pages,
        {
            "EMPLOYER_NAME": "Employer Name",
            "EMPLOYEE_NAME": "Employee Name",
            "EMPLOYEE_ID": "Employee ID",
            "DESIGNATION": "Designation",
            "DEPARTMENT": "Department",
            "EMPLOYMENT_TYPE": "Employment Type",
            "DATE_OF_JOINING": "Date of Joining",
            "EMPLOYMENT_STATUS": "Employment Status",
            "WORK_LOCATION": "Work Location",
            "ANNUAL_GROSS_SALARY": "Annual Gross Salary",
            "HR_CONTACT": "HR Contact",
            "DOCUMENT_DATE": "Document Date",
        },
    )


def extract_property_fields(pages: list[dict]):
    return extract_labeled_fields(
        pages,
        {
            "PROPERTY_REFERENCE": "Property Reference",
            "PROPERTY_ADDRESS": "Property Address",
            "PROPERTY_TYPE": "Property Type",
            "OWNERSHIP_NAME": "Ownership Name",
            "OWNERSHIP_TYPE": "Ownership Type",
            "BUILT_UP_AREA": "Built-up Area",
            "LAND_PLOT_AREA": "Land / Plot Area",
            "DECLARED_PURCHASE_VALUE": "Declared Purchase Value",
            "ESTIMATED_MARKET_VALUE": "Estimated Market Value",
            "REGISTRATION_REFERENCE": "Registration Reference",
            "REGISTRATION_DATE": "Registration Date",
            "SELLER_NAME": "Seller Name",
        },
    )


def extract_bank_statement_fields(pages: list[dict]):
    fields = extract_labeled_fields(
        pages,
        {
            "ACCOUNT_HOLDER": "Account Holder",
            "ACCOUNT_NUMBER": "Account Number",
            "ACCOUNT_TYPE": "Account Type",
            "IFSC": "IFSC",
            "BRANCH": "Branch",
            "STATEMENT_PERIOD": "Statement Period",
            "OPENING_BALANCE": "Opening Balance",
            "CLOSING_BALANCE": "Closing Balance",
            "TOTAL_CREDITS": "Total Credits",
            "TOTAL_DEBITS": "Total Debits",
            "CREDIT_TRANSACTION_COUNT": "Credit Transaction Count",
            "DEBIT_TRANSACTION_COUNT": "Debit Transaction Count",
        },
    )

    lines = [
        line.strip()
        for page in pages
        for line in page["text"].splitlines()
        if line.strip()
    ]

    transaction_pattern = re.compile(r"^(\d{2}-[A-Za-z]{3}-\d{4})\s*\|\s*(.+)$")
    amount_pattern = re.compile(
        r"(-\s*INR\s*[\d,]+\.\d{2}|INR\s*[\d,]+\.\d{2}|"
        r"-?[\d,]+\.\d{2})",
        re.IGNORECASE,
    )

    transaction_number = 0

    for index, line in enumerate(lines):
        match = transaction_pattern.match(line)

        if not match:
            continue

        transaction_date = match.group(1)
        description_and_amount = match.group(2)

        amount_match = amount_pattern.search(description_and_amount)

        if amount_match:
            description = description_and_amount[: amount_match.start()].strip()
            amount = amount_match.group(1).strip()
        elif index + 1 < len(lines):
            description = description_and_amount
            amount_match = amount_pattern.search(lines[index + 1])

            if not amount_match:
                continue

            amount = amount_match.group(1).strip()
        else:
            continue

        transaction_number += 1

        fields[f"TRANSACTION_{transaction_number}_DATE"] = transaction_date
        fields[f"TRANSACTION_{transaction_number}_DESCRIPTION"] = description
        fields[f"TRANSACTION_{transaction_number}_AMOUNT"] = amount

    fields["TRANSACTION_COUNT_EXTRACTED"] = str(transaction_number)

    return fields


def normalize_money_fields(fields: dict):
    """Keep original values and add normalized decimal-string values."""

    money_fields = [
        "BASIC_SALARY",
        "HRA",
        "CONVEYANCE_ALLOWANCE",
        "SPECIAL_ALLOWANCE",
        "GROSS_SALARY",
        "PF",
        "PROFESSIONAL_TAX",
        "TDS",
        "OTHER_DEDUCTIONS",
        "TOTAL_DEDUCTIONS",
        "NET_SALARY",
        "ANNUAL_GROSS_SALARY",
        "OPENING_BALANCE",
        "CLOSING_BALANCE",
        "TOTAL_CREDITS",
        "TOTAL_DEBITS",
        "DECLARED_PURCHASE_VALUE",
        "ESTIMATED_MARKET_VALUE",
    ]

    normalized = {}

    money_fields.extend(
        [
            field_name
            for field_name in fields
            if field_name.startswith("TRANSACTION_") and field_name.endswith("_AMOUNT")
        ]
    )

    for field_name in money_fields:
        raw_value = fields.get(field_name)

        if not raw_value:
            continue

        match = re.search(
            r"(-)?\s*(?:INR\s*)?([\d,]+(?:\.\d{1,2})?)", str(raw_value), re.IGNORECASE
        )

        if not match:
            continue

        try:
            amount = Decimal(match.group(2).replace(",", ""))

            if match.group(1):
                amount = -amount

            normalized[f"{field_name}_NORMALIZED"] = format(
                amount.quantize(Decimal("0.01")), ".2f"
            )

        except InvalidOperation:
            continue

    return normalized


def process_document_extraction(db: Session, document_id: int):

    document = db.query(UploadedDocument).filter_by(document_id=document_id).first()

    if not document:
        raise LookupError("Document not found")

    extracted_fields = {}
    error_message = None

    try:
        if document.file_format.lower() != "pdf":
            raise ValueError("PDF extraction is currently supported only")

        pages = extract_pdf_text(document.file_path)

        extractors = {
            "PAN": extract_pan_fields,
            "AADHAAR": extract_aadhaar_fields,
            "SALARY_SLIP": extract_salary_slip_fields,
            "BANK_STATEMENT": extract_bank_statement_fields,
            "EMPLOYMENT_PROOF": extract_employment_fields,
            "PROPERTY_DOCUMENT": extract_property_fields,
        }

        required_fields = {
            "PAN": ["NAME", "PARENT_NAME", "PAN_NUMBER", "DATE_OF_BIRTH"],
            "AADHAAR": ["NAME", "DATE_OF_BIRTH", "AADHAAR_REFERENCE", "ADDRESS"],
            "SALARY_SLIP": [
                "EMPLOYEE_NAME",
                "EMPLOYER_NAME",
                "PAY_PERIOD",
                "GROSS_SALARY",
                "TOTAL_DEDUCTIONS",
                "NET_SALARY",
            ],
            "BANK_STATEMENT": [
                "ACCOUNT_HOLDER",
                "ACCOUNT_NUMBER",
                "STATEMENT_PERIOD",
                "OPENING_BALANCE",
                "CLOSING_BALANCE",
            ],
            "EMPLOYMENT_PROOF": [
                "EMPLOYEE_NAME",
                "EMPLOYER_NAME",
                "EMPLOYEE_ID",
                "DATE_OF_JOINING",
            ],
            "PROPERTY_DOCUMENT": [
                "PROPERTY_REFERENCE",
                "PROPERTY_ADDRESS",
                "PROPERTY_TYPE",
                "OWNERSHIP_NAME",
            ],
        }

        extractor = extractors.get(document.document_type)

        if not extractor:
            raise ValueError(f"No extractor available for {document.document_type}")

        extracted_fields = extractor(pages)

        # Add normalized decimal strings without replacing raw values.
        extracted_fields.update(normalize_money_fields(extracted_fields))

        required = required_fields[document.document_type]

        if all(extracted_fields.get(field) for field in required):
            extraction_status = "EXTRACTED"
        else:
            extraction_status = "PARTIAL"

    except Exception as error:  # noqa: BLE001
        extraction_status = "FAILED"
        error_message = str(error)[:500]

    extraction = DocumentExtraction(
        document_id=document_id,
        extraction_status=extraction_status,
        extraction_method="PYMUPDF_TEXT",
        error_message=error_message,
    )

    try:
        db.add(extraction)
        db.flush()

        for field_name, field_value in extracted_fields.items():
            db.add(
                DocumentExtractionField(
                    extraction_id=extraction.extraction_id,
                    field_name=field_name,
                    field_value=str(field_value),
                )
            )

        db.commit()
        db.refresh(extraction)

        return {
            "extraction_id": extraction.extraction_id,
            "document_id": document_id,
            "extraction_status": extraction.extraction_status,
            "extracted_fields": extracted_fields,
            "error_message": extraction.error_message,
        }

    except Exception:
        db.rollback()
        raise
