"""Pydantic schemas for web API."""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any


class Reference(BaseModel):
    """A source used to support an answer."""
    title: str
    url: str = ""
    snippet: str = ""
    source: Optional[str] = None
    page: Optional[str] = None


class SaveCandidate(BaseModel):
    """Content that may be saved to the knowledge base."""
    content: str
    metadata: Dict[str, Any]
    source_id: str


class AnswerResult(BaseModel):
    """Final answer returned to the client."""
    answer: str
    answer_source: str
    references: List[Reference] = Field(default_factory=list)
    save_candidate: Optional[SaveCandidate] = None


class ChatRequest(BaseModel):
    """Request to ask a question."""
    question: str
    enable_web_search: bool = True
    search_mode: str = "normal"  # "normal" | "deep"


class KBStatus(BaseModel):
    """Knowledge base status."""
    collection_name: str
    doc_count: int
    sources: List[str]
    source_pages: Dict[str, List[str]]


class AddSourceRequest(BaseModel):
    """Request to add a source to KB."""
    path: str
    mode: Optional[str] = None  # "fast" | "balanced" | "fine"


class SaveCandidateRequest(BaseModel):
    """Request to save a candidate to KB."""
    content: str
    metadata: Dict[str, Any]
    source_id: str


class WebSearchRequest(BaseModel):
    """Request to search the web directly."""
    query: str
    max_results: int = 6


class MessageResponse(BaseModel):
    """Simple message response."""
    message: str
    status: str = "ok"


class ErrorResponse(BaseModel):
    """Error response."""
    error: str
    status: str = "error"
