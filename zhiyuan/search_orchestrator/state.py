"""Search Orchestrator 数据模型"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, TypedDict, Optional

# 复用现有 Reference 类型
from qa.types import Reference


@dataclass
class Evidence:
    """单条证据，包含提取的正文和元数据"""
    evidence_id: str
    title: str
    url: str
    raw_content: str
    cleaned_content: str
    relevance_score: float
    relevance_reason: str
    is_relevant: bool
    publisher: str | None = None
    published_date: str | None = None
    supporting_excerpts: list[str] = field(default_factory=list)
    tavily_score: float | None = None
    is_primary_source: bool = False

    @staticmethod
    def generate_id(url: str, title: str) -> str:
        payload = f"{url}:{title}".encode("utf-8")
        return hashlib.sha256(payload).hexdigest()[:16]


@dataclass
class VerifiedClaim:
    """已验证的声明"""
    claim: str
    evidence_ids: list[str]
    verification_status: str  # verified/partially_verified/conflicting/unsupported
    confidence: float
    conflict_description: str | None = None
    is_inference: bool = False

    # 状态常量
    STATUS_VERIFIED = "verified"
    STATUS_PARTIALLY_VERIFIED = "partially_verified"
    STATUS_CONFLICTING = "conflicting"
    STATUS_UNSUPPORTED = "unsupported"


@dataclass
class Citation:
    """引用信息"""
    citation_id: int
    evidence_id: str
    title: str
    url: str
    publisher: str | None = None
    published_date: str | None = None
    supporting_excerpt: str | None = None


@dataclass
class SearchResponse:
    """搜索响应，对外返回结果"""
    query: str
    references: list[Reference]
    evidence: list[Evidence]
    verified_claims: list[VerifiedClaim]
    citations: list[Citation]
    missing_information: list[str]
    conflicts: list[str]
    provider_used: str  # "tavily" / "ddgs_fallback"
    fallback_used: bool
    search_rounds: int
    mode: str  # "normal" / "deep"

    def to_web_refs_format(self) -> str:
        """转换为现有 agentic_graph.py 期望的 web_refs 格式"""
        lines = []
        for idx, ref in enumerate(self.references, 1):
            lines.append(f"[{idx}] {ref.title}\nURL: {ref.url}\n摘要: {ref.snippet}")
        return "\n\n".join(lines)


class SearchState(TypedDict, total=False):
    """LangGraph 工作流状态"""
    original_query: str
    search_mode: str
    max_results: int
    extract_content: bool
    generated_queries: list[str]
    raw_results: list[Reference]
    filtered_results: list[Reference]
    evidence: list[Evidence]
    verified_claims: list[VerifiedClaim]
    citations: list[Citation]
    missing_information: list[str]
    conflicts: list[str]
    search_round: int
    errors: list[str]
    fallback_used: bool
