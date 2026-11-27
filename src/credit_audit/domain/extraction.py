"""Extraction domain: what we accept as a field, and what counts as evidence."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from credit_audit.domain.document import BBox


class FieldName(str, Enum):
    APPLICANT_NAME = "applicant_name"
    ID_NUMBER = "id_number"
    DATE_OF_BIRTH = "date_of_birth"
    EMPLOYER = "employer"
    OCCUPATION = "occupation"
    MONTHLY_INCOME = "monthly_income"
    ANNUAL_INCOME = "annual_income"
    ACCOUNT_NUMBER = "account_number"
    AVG_MONTHLY_BALANCE = "avg_monthly_balance"
    SALARY_CREDIT = "salary_credit"
    LOAN_AMOUNT = "loan_amount"
    LOAN_TENOR_MONTHS = "loan_tenor_months"
    EXISTING_DEBT_MONTHLY = "existing_debt_monthly"
    PLS_GRADE = "pls_grade"
    OUTSTANDING_BALANCE = "outstanding_balance"
    DELINQUENCIES_12M = "delinquencies_12m"
    ISSUE_DATE = "issue_date"


class FieldCandidate(BaseModel):
    """What a model returns for one field, before grounding."""

    value: Any = None
    quote: str | None = None
    confidence: float = 0.0


class Evidence(BaseModel):
    doc_id: str
    page: int
    block_id: str
    quote: str
    bbox: BBox | None = None


class ExtractedField(BaseModel):
    name: str
    value: Any = None
    confidence: float = 0.0
    evidence: list[Evidence] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    @property
    def accepted(self) -> bool:
        """A field is accepted only when it carries at least one locatable quote."""
        return self.value is not None and bool(self.evidence)


class ExtractionResult(BaseModel):
    doc_id: str
    doc_type: str
    fields: dict[str, ExtractedField] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)

    def get(self, name: str | FieldName) -> ExtractedField | None:
        return self.fields.get(FieldName(name).value if isinstance(name, str) else name.value)

    def value(self, name: str | FieldName) -> Any:
        field = self.get(name)
        return field.value if field else None

    def accepted(self) -> dict[str, ExtractedField]:
        return {name: field for name, field in self.fields.items() if field.accepted}
