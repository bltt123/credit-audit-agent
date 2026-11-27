"""Observability: spans, cost metering, run records.

The eval report is generated from these records, not from hand-copied numbers -
so "cost per document" and "p95 latency" are reproducible by anyone who reruns
the suite.
"""

from credit_audit.observability.cost import CostMeter
from credit_audit.observability.tracing import Span, Tracer

__all__ = ["CostMeter", "Span", "Tracer"]
