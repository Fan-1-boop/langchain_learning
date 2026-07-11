"""引用生成器"""
from __future__ import annotations

from typing import Any, Optional

from .state import Evidence, VerifiedClaim, Citation, Reference
from .utils import extract_domain, extract_date_from_text


class CitationBuilder:
    """引用生成器"""

    def __init__(self):
        pass

    def build_citations(
        self,
        evidence_list: list[Evidence],
        verified_claims: Optional[list[VerifiedClaim]] = None,
    ) -> list[Citation]:
        """
        构建引用列表

        返回按首次出现顺序编号的 Citation 列表
        """
        citations = []
        url_to_citation_id: dict[str, int] = {}

        for idx, evidence in enumerate(evidence_list, 1):
            if evidence.url in url_to_citation_id:
                continue  # 已存在，跳过

            citation = Citation(
                citation_id=idx,
                evidence_id=evidence.evidence_id,
                title=evidence.title,
                url=evidence.url,
                publisher=evidence.publisher or extract_domain(evidence.url),
                published_date=evidence.published_date or self._extract_publish_date(evidence),
                supporting_excerpt=evidence.supporting_excerpts[0] if evidence.supporting_excerpts else None,
            )
            citations.append(citation)
            url_to_citation_id[evidence.url] = idx

        return citations

    def build_citation_string(self, citations: list[Citation]) -> str:
        """
        构建文末引用字符串

        格式:
        [1] 标题 — 发布机构
            日期：2026-xx-xx
            URL：https://...
        """
        lines = []
        for citation in citations:
            lines.append(f"[{citation.citation_id}] {citation.title}")
            if citation.publisher:
                lines.append(f"    发布机构：{citation.publisher}")
            if citation.published_date:
                lines.append(f"    日期：{citation.published_date}")
            lines.append(f"    URL：{citation.url}")
            lines.append("")

        return "\n".join(lines)

    def convert_to_references(self, evidence_list: list[Evidence]) -> list[Reference]:
        """将 Evidence 列表转换为 Reference 列表（保持兼容）"""
        return [
            Reference(
                title=e.title,
                url=e.url,
                snippet=e.cleaned_content[:500] if e.cleaned_content else (e.supporting_excerpts[0] if e.supporting_excerpts else ""),
            )
            for e in evidence_list
        ]

    def _extract_publish_date(self, evidence: Evidence) -> str | None:
        """尝试从证据中提取发布日期"""
        # 先看是否已有
        if evidence.published_date:
            return evidence.published_date

        # 从内容中提取
        date = extract_date_from_text(evidence.raw_content)
        if date:
            return date

        return None
