"""Structured result types used by the deterministic QA flow."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Reference:
    """A source used to support an answer."""

    title: str
    url: str = ""
    snippet: str = ""
    source: Optional[str] = None
    page: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "source": self.source,
            "page": self.page,
        }


@dataclass
class SaveCandidate:
    """Content that may be saved to the knowledge base after approval."""

    content: str
    metadata: Dict[str, Any]
    source_id: str


@dataclass
class AnswerResult:
    """Final answer returned to the CLI."""

    answer: str
    answer_source: str
    references: List[Reference] = field(default_factory=list)
    save_candidate: Optional[SaveCandidate] = None


@dataclass
class WebSearchResult:
    """Rich web-search result: references plus evidence-checker output.

    ``verified_claims`` holds ``answer_generator.VerifiedClaim`` instances.
    It is loosely typed here to avoid a circular import with
    ``search_orchestrator`` (which itself imports :class:`Reference`).
    """

    references: List[Reference] = field(default_factory=list)
    verified_claims: List[Any] = field(default_factory=list)
    conflicts: List[str] = field(default_factory=list)
    missing_info: List[str] = field(default_factory=list)
    fallback_used: bool = False

