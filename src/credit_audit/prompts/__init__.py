"""Versioned prompt templates.

Prompts are data: they live next to the code that renders them, every change is a
diff, and `versions/` keeps the snapshots that regression runs pin to.
"""

from __future__ import annotations

from functools import lru_cache
from importlib import resources


@lru_cache(maxsize=32)
def load(name: str) -> str:
    """Load a prompt template by name (without the .md suffix)."""
    filename = name if name.endswith(".md") else f"{name}.md"
    return resources.files(__package__).joinpath(filename).read_text(encoding="utf-8")
