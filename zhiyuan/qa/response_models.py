"""Enhanced response models for ZhiYuan API.

This module provides:
- CitationResponse: Structured citation data
- AnswerMetadata: Metadata about the answer
- AnswerResponse: Full structured answer response with Markdown
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class AnswerFormat(str, Enum):
    """The format of the answer content."""
    MARKDOWN = "markdown"
    PLAIN_TEXT = "plain_text"


class AnswerType(str, Enum):
    """The type of the answer."""
    ANSWER = "answer"
    ERROR = "error"


@dataclass
class CitationResponse:
    """A single citation/reference for the answer."""
    id: int
    title: str
    url: str
    publisher: Optional[str] = None
    published_date: Optional[str] = None
    excerpt: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "url": self.url,
            "publisher": self.publisher,
            "published_date": self.published_date,
            "excerpt": self.excerpt,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CitationResponse":
        return cls(
            id=data.get("id", 0),
            title=data.get("title", ""),
            url=data.get("url", ""),
            publisher=data.get("publisher"),
            published_date=data.get("published_date"),
            excerpt=data.get("excerpt"),
        )


@dataclass
class AnswerMetadata:
    """Metadata about the answer."""
    intent: Optional[str] = None
    depth: str = "standard"
    used_web_search: bool = False
    used_rag: bool = False
    used_evidence_checker: bool = False
    answer_source: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "intent": self.intent,
            "depth": self.depth,
            "used_web_search": self.used_web_search,
            "used_rag": self.used_rag,
            "used_evidence_checker": self.used_evidence_checker,
            "answer_source": self.answer_source,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AnswerMetadata":
        return cls(
            intent=data.get("intent"),
            depth=data.get("depth", "standard"),
            used_web_search=data.get("used_web_search", False),
            used_rag=data.get("used_rag", False),
            used_evidence_checker=data.get("used_evidence_checker", False),
            answer_source=data.get("answer_source"),
        )


@dataclass
class AnswerResponse:
    """Full structured answer response.

    This provides:
    - type: Answer type (answer/error)
    - format: Content format (markdown/plain_text)
    - answer: The actual answer content
    - citations: Structured citation data
    - metadata: Answer metadata
    """
    type: AnswerType = AnswerType.ANSWER
    format: AnswerFormat = AnswerFormat.MARKDOWN
    answer: str = ""
    citations: List[CitationResponse] = field(default_factory=list)
    metadata: AnswerMetadata = field(default_factory=AnswerMetadata)

    # For backward compatibility - keep the old fields
    answer_source: Optional[str] = None
    references: List[Any] = field(default_factory=list)
    save_candidate: Optional[Any] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type.value if isinstance(self.type, Enum) else self.type,
            "format": self.format.value if isinstance(self.format, Enum) else self.format,
            "answer": self.answer,
            "citations": [c.to_dict() for c in self.citations],
            "metadata": self.metadata.to_dict(),
            # Backward compatibility fields
            "answer_source": self.answer_source or self.metadata.answer_source,
            "references": self.references,
            "save_candidate": self.save_candidate,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AnswerResponse":
        type_val = data.get("type", "answer")
        if isinstance(type_val, str):
            try:
                type_val = AnswerType(type_val)
            except ValueError:
                type_val = AnswerType.ANSWER

        format_val = data.get("format", "markdown")
        if isinstance(format_val, str):
            try:
                format_val = AnswerFormat(format_val)
            except ValueError:
                format_val = AnswerFormat.PLAIN_TEXT

        citations_data = data.get("citations", [])
        citations = [CitationResponse.from_dict(c) for c in citations_data]

        metadata_data = data.get("metadata", {})
        metadata = AnswerMetadata.from_dict(metadata_data)

        return cls(
            type=type_val,
            format=format_val,
            answer=data.get("answer", ""),
            citations=citations,
            metadata=metadata,
            # Backward compatibility fields
            answer_source=data.get("answer_source"),
            references=data.get("references", []),
            save_candidate=data.get("save_candidate"),
        )

    def to_compat_answer_result(self) -> Dict[str, Any]:
        """Convert to the old AnswerResult format for backward compatibility."""
        return {
            "answer": self.answer,
            "answer_source": self.answer_source or self.metadata.answer_source or "unknown",
            "references": self.references,
            "save_candidate": self.save_candidate,
        }

    @classmethod
    def create_error(
        cls,
        message: str,
        answer_source: str = "error",
    ) -> "AnswerResponse":
        """Create an error response."""
        return cls(
            type=AnswerType.ERROR,
            format=AnswerFormat.PLAIN_TEXT,
            answer=message,
            metadata=AnswerMetadata(answer_source=answer_source),
            answer_source=answer_source,
        )

    @classmethod
    def create_simple(
        cls,
        answer: str,
        answer_source: str = "unknown",
        format: AnswerFormat = AnswerFormat.MARKDOWN,
        intent: Optional[str] = None,
        depth: str = "standard",
    ) -> "AnswerResponse":
        """Create a simple answer response."""
        return cls(
            type=AnswerType.ANSWER,
            format=format,
            answer=answer,
            metadata=AnswerMetadata(
                intent=intent,
                depth=depth,
                answer_source=answer_source,
            ),
            answer_source=answer_source,
        )
