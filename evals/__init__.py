"""Evaluation harness.

Lives beside `src/` on purpose: verifiers reuse `domain/` and `rules/` so the
grader and the runtime cannot drift, and the datasets stay reviewable as diffs.
"""
