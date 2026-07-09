"""Conceptual graph-store interfaces reserved for the next KB stage.

This module intentionally has no Neo4j or graph database dependency yet. It
defines the seam future ingestion and retrieval code can implement when the
project is ready to add entity/relation extraction and graph querying.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Protocol


@dataclass
class GraphFact:
    """A source-grounded entity relation extracted from a document chunk."""

    subject: str
    relation: str
    object: str
    source_id: str
    chunk_id: str = ""


class GraphStore(Protocol):
    """Persistence interface for extracted graph facts."""

    def upsert_facts(self, facts: Iterable[GraphFact]) -> None:
        ...

    def query_facts(self, query: str, limit: int = 10) -> List[GraphFact]:
        ...


class GraphRetriever(Protocol):
    """Retrieval interface that can be composed with vector retrieval later."""

    def retrieve(self, query: str, limit: int = 10) -> List[GraphFact]:
        ...

