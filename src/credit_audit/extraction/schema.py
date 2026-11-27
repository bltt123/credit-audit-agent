"""Field schema registry.

One table defines, per document type, which fields we want, how to validate them,
and which anchor phrase the deterministic mock (and the prompt) should look for.
Keeping this as data means adding a document type is a table edit, not a code
change across five modules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from credit_audit.domain.document import DocumentType
from credit_audit.domain.extraction import FieldName

Kind = Literal["text", "money", "date", "id", "int", "enum"]


@dataclass(frozen=True)
class FieldSpec:
    name: FieldName
    kind: Kind
    label: str
    required: bool = True
    pattern: str | None = None
    enum: tuple[str, ...] = ()
    minimum: float | None = None
    maximum: float | None = None
    anchors: tuple[str, ...] = field(default_factory=tuple)

    def to_contract(self) -> dict[str, Any]:
        return {
            "name": self.name.value,
            "kind": self.kind,
            "label": self.label,
            "required": self.required,
            "enum": list(self.enum),
            "min": self.minimum,
            "max": self.maximum,
        }


_MONEY = r"(?:HKD|USD|CNY|HK\$)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)"

FIELD_SPECS: dict[DocumentType, tuple[FieldSpec, ...]] = {
    DocumentType.ID_CARD: (
        FieldSpec(FieldName.APPLICANT_NAME, "text", "full name on the identity document", anchors=("Name",)),
        FieldSpec(FieldName.ID_NUMBER, "id", "HKID or national id number", anchors=("HKID", "ID No")),
        FieldSpec(FieldName.DATE_OF_BIRTH, "date", "date of birth", anchors=("Date of Birth", "DOB")),
    ),
    DocumentType.LOAN_APPLICATION: (
        FieldSpec(FieldName.APPLICANT_NAME, "text", "applicant declared name", anchors=("Applicant", "Name")),
        FieldSpec(
            FieldName.LOAN_AMOUNT, "money", "requested principal", anchors=("Requested Amount", "Loan Amount")
        ),
        FieldSpec(FieldName.LOAN_TENOR_MONTHS, "int", "requested tenor in months", anchors=("Tenor",)),
        FieldSpec(
            FieldName.MONTHLY_INCOME,
            "money",
            "income declared by the applicant",
            anchors=("Declared Monthly Income", "Monthly Income"),
        ),
        FieldSpec(
            FieldName.EXISTING_DEBT_MONTHLY,
            "money",
            "existing monthly debt declared by the applicant",
            required=False,
            anchors=("Existing Monthly Debt",),
        ),
    ),
    DocumentType.INCOME_PROOF: (
        FieldSpec(FieldName.EMPLOYER, "text", "employer legal name", anchors=("Employer",)),
        FieldSpec(
            FieldName.OCCUPATION, "text", "job title", required=False, anchors=("Position", "Occupation")
        ),
        FieldSpec(
            FieldName.MONTHLY_INCOME,
            "money",
            "monthly income stated by the employer",
            anchors=("Monthly Income",),
        ),
        FieldSpec(FieldName.ISSUE_DATE, "date", "document issue date", anchors=("Issue Date",)),
    ),
    DocumentType.BANK_STATEMENT: (
        FieldSpec(
            FieldName.ACCOUNT_NUMBER, "text", "account number", anchors=("Account Number", "Account No")
        ),
        FieldSpec(
            FieldName.AVG_MONTHLY_BALANCE,
            "money",
            "average monthly balance",
            anchors=("Average Monthly Balance", "Avg Balance"),
        ),
        FieldSpec(FieldName.SALARY_CREDIT, "money", "latest salary credit", anchors=("Salary Credit",)),
    ),
    DocumentType.TU_REPORT: (
        FieldSpec(
            FieldName.PLS_GRADE,
            "enum",
            "TU PLS grade",
            enum=("A", "B", "C", "D", "E", "F", "G", "H"),
            anchors=("PLS Grade",),
        ),
        FieldSpec(
            FieldName.OUTSTANDING_BALANCE,
            "money",
            "total outstanding balance",
            anchors=("Outstanding Balance",),
        ),
        FieldSpec(
            FieldName.DELINQUENCIES_12M,
            "int",
            "delinquencies in the last 12 months",
            anchors=("Delinquencies",),
        ),
    ),
    DocumentType.BUSINESS_LICENSE: (
        FieldSpec(FieldName.EMPLOYER, "text", "registered company name", anchors=("Company Name",)),
        FieldSpec(FieldName.ISSUE_DATE, "date", "license issue date", anchors=("Issue Date",)),
    ),
    DocumentType.TAX_RETURN: (
        FieldSpec(FieldName.ANNUAL_INCOME, "money", "annual income reported", anchors=("Annual Income",)),
        FieldSpec(FieldName.ISSUE_DATE, "date", "assessment date", anchors=("Assessment Date", "Issue Date")),
    ),
}

# Anchor -> regex used by the deterministic mock adapter. Real providers get the
# anchor through the prompt contract instead; the anchor list is shared.
_ANCHOR_PATTERNS: dict[FieldName, str] = {
    FieldName.APPLICANT_NAME: r"(?:Name|Applicant|Name on Card)\s*[:：]\s*([^\n]+)",
    FieldName.ID_NUMBER: r"(?:HKID|ID No(?:mber)?)\s*[:：]\s*([A-Z]{1,2}[0-9]{6}\(?[0-9A]\)?)",
    FieldName.DATE_OF_BIRTH: r"(?:Date of Birth|DOB)\s*[:：]\s*([0-9]{4}-[0-9]{2}-[0-9]{2})",
    FieldName.LOAN_AMOUNT: r"(?:Requested Amount|Loan Amount)\s*[:：]\s*" + _MONEY,
    FieldName.LOAN_TENOR_MONTHS: r"Tenor\s*[:：]\s*([0-9]{1,3})",
    FieldName.MONTHLY_INCOME: r"(?:Monthly Income|Declared Monthly Income)\s*[:：]\s*" + _MONEY,
    FieldName.EXISTING_DEBT_MONTHLY: r"(?:Existing Monthly Debt|Existing Debt)\s*[:：]\s*" + _MONEY,
    FieldName.EMPLOYER: r"(?:Employer|Company Name)\s*[:：]\s*([^\n]+)",
    FieldName.OCCUPATION: r"(?:Position|Occupation|Title)\s*[:：]\s*([^\n]+)",
    FieldName.ISSUE_DATE: r"(?:Issue Date|Assessment Date)\s*[:：]\s*([0-9]{4}-[0-9]{2}-[0-9]{2})",
    FieldName.ACCOUNT_NUMBER: r"(?:Account Number|Account No)\s*[:：]\s*([0-9\- ]{6,})",
    FieldName.AVG_MONTHLY_BALANCE: r"(?:Average Monthly Balance|Avg Balance)\s*[:：]\s*" + _MONEY,
    FieldName.SALARY_CREDIT: r"Salary Credit\s*[:：]\s*" + _MONEY,
    FieldName.PLS_GRADE: r"PLS Grade\s*[:：]\s*([A-H])",
    FieldName.OUTSTANDING_BALANCE: r"Outstanding Balance\s*[:：]\s*" + _MONEY,
    FieldName.DELINQUENCIES_12M: r"Delinquencies\s*(?:\(12M\))?\s*[:：]\s*([0-9]{1,2})",
    FieldName.ANNUAL_INCOME: r"Annual Income\s*[:：]\s*" + _MONEY,
}

# Documents that must be present for a complete application.
REQUIRED_DOCUMENTS: tuple[DocumentType, ...] = (
    DocumentType.ID_CARD,
    DocumentType.INCOME_PROOF,
    DocumentType.BANK_STATEMENT,
    DocumentType.TU_REPORT,
)


def specs_for(doc_type: DocumentType | str) -> tuple[FieldSpec, ...]:
    return FIELD_SPECS.get(DocumentType(doc_type), ())


def hints_for(doc_type: DocumentType | str) -> dict[str, str]:
    return {spec.name.value: _ANCHOR_PATTERNS.get(spec.name, "") for spec in specs_for(doc_type)}


def contract_for(doc_type: DocumentType | str) -> list[dict[str, Any]]:
    return [spec.to_contract() for spec in specs_for(doc_type)]
