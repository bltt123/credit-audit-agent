"""Synthetic corpus and fixtures.

The generator is part of the package (not the eval harness) because both the demo
and the evaluation need the same bytes. Everything is seeded: `(variant, seed)`
fully determines the documents and their expected outcome.
"""

from credit_audit.testing.synth import VARIANTS, Case, build_case, synth_corpus

__all__ = ["Case", "VARIANTS", "build_case", "synth_corpus"]
