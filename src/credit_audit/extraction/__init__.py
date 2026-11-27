"""Extraction: schema registry, context assembly, LLM call, evidence, confidence."""

from credit_audit.extraction.confidence import assess_value, coerce, combine_confidence
from credit_audit.extraction.evidence import ground_field, ground_quote
from credit_audit.extraction.extractor import FieldExtractor
from credit_audit.extraction.schema import FIELD_SPECS, FieldSpec, contract_for, hints_for, specs_for

__all__ = [
    "FIELD_SPECS",
    "FieldExtractor",
    "FieldSpec",
    "assess_value",
    "coerce",
    "combine_confidence",
    "contract_for",
    "ground_field",
    "ground_quote",
    "hints_for",
    "specs_for",
]
