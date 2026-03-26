from __future__ import annotations

from typing import Protocol


class StructuredStore(Protocol):
    """Protocol for stores that support structured queries (SQL, etc.)."""

    def get_schema_description(self) -> str:
        """Return a human-readable description of the data schema.

        For SQL stores this is the CREATE TABLE statement + sample rows.
        The LLM uses this to write valid queries.
        """
        ...

    def execute(self, query: str) -> str:
        """Execute a query string and return formatted results."""
        ...


class SemanticStore(Protocol):
    """Protocol for stores that support semantic similarity search."""

    def get_capabilities_description(self) -> str:
        """Describe what content is searchable and what metadata filters are available.

        Used to build the LLM system prompt dynamically.
        """
        ...

    def search(self, query: str, top_k: int = 5, filters: dict | None = None) -> str:
        """Run a semantic similarity search and return formatted results."""
        ...
