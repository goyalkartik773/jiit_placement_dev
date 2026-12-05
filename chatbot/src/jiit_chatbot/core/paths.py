"""Repository path resolution.

Modules that need to reach a data file (``.env``, the knowledge base, the
retrieval cache) resolve it here instead of counting ``Path(__file__).parents``
levels. A file can then be moved within the package without silently pointing
at the wrong directory - the failure mode a hard-coded parent index produces.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

__all__ = [
    "CHATBOT_ROOT",
    "KNOWLEDGE_BASE_ROOT",
    "REPO_ROOT",
    "RETRIEVAL_CACHE_DIR",
    "find_repo_root",
]


def find_repo_root(start: Optional[Path] = None) -> Path:
    """Walk upwards from *start* until the repository root is found.

    The repository root is the first ancestor holding both a ``chatbot`` and a
    ``frontend`` directory; a ``.git`` entry is accepted as a fallback so the
    helper still works if directories are renamed.

    Args:
        start: Directory (or file) to start from. Defaults to this file.

    Returns:
        The absolute repository root.

    Raises:
        RuntimeError: If no repository root is found, which means the package
            has been copied out of its repository.
    """
    origin = (start or Path(__file__)).resolve()
    for candidate in (origin, *origin.parents):
        if (candidate / "chatbot").is_dir() and (candidate / "frontend").is_dir():
            return candidate
        if (candidate / ".git").exists():
            return candidate
    raise RuntimeError(
        f"Could not locate the repository root from {origin}; "
        "jiit_chatbot must be run from inside its repository."
    )


REPO_ROOT: Path = find_repo_root()
"""Repository root - owns ``chatbot/`` and ``frontend/``."""

CHATBOT_ROOT: Path = REPO_ROOT / "chatbot"
"""The ``chatbot/`` tree: package source, evaluation suites, knowledge base."""

KNOWLEDGE_BASE_ROOT: Path = CHATBOT_ROOT / "database-knowledge-base"
"""Authoritative catalogs, business rules, relationships and function definitions."""

RETRIEVAL_CACHE_DIR: Path = CHATBOT_ROOT / ".retrieval_cache"
"""On-disk dense index cache; git-ignored and rebuilt on demand."""
