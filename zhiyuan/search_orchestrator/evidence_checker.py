"""Evidence Checker - 两阶段证据检查器"""
from __future__ import annotations

import json
from typing import Any, Protocol, Optional
from dataclasses import dataclass

from .state import Evidence, VerifiedClaim, Reference
from .config import SearchOrchestratorConfig
from .utils import extract_domain, is_primary_source_domain


class LLMProvider(Protocol):
    """LLM 提供者协议"""
    def invoke(self, prompt: str) -> Any: ...


class EvidenceChecker:
    """两阶段证据检查器"""

    def __init__(
        self,
        llm: LLMProvider,
        config: SearchOrchestratorConfig,
    ):
        self.llm = llm
        self.config = config

    # =========================================================================
    # 阶段 1: 相关性检查
    # =========================================================================

    def check_relevance(
        self,
        query: str,
        references: list[Reference],
        contents: Optional[dict[str, str]] = None,  # url -> content
    ) -> list[Evidence]:
        """
        检查每条搜索结果的相关性

        返回 Evidence 列表
        """
        contents = contents or {}
        evidence_list = []

        # 限制检查数量，控制成本
        max_check = min(len(references), self.config.evidence_max_results_to_check)

        for i, ref in enumerate(references[:max_check]):
            content = contents.get(ref.url, ref.snippet or "")
            evidence = self._check_single_relevance(query, ref, content, i)
            evidence_list.append(evidence)

        # 过滤低于阈值的结果
        filtered = [
            e for e in evidence_list
            if e.is_relevant or e.relevance_score >= self.config.evidence_relevance_threshold
        ]

        # 如果过滤后结果太少，保留前几个
        if len(filtered) < 2 and len(evidence_list) >= 2:
            filtered = evidence_list[:2]
            for e in filtered:
                e.is_relevant = True

        return filtered

    def _check_single_relevance(
        self,
        query: str,
        ref: Reference,
        content: str,
        index: int,
    ) -> Evidence:
        """检查单条结果的相关性"""
        # 快速规则检查
        domain = extract_domain(ref.url)
        is_primary = is_primary_source_domain(domain)

        # LLM 深度检查
        llm_score, reason = self._llm_check_relevance(query, ref, content)

        return Evidence(
            evidence_id=Evidence.generate_id(ref.url, ref.title),
            title=ref.title,
            url=ref.url,
            raw_content=content,
            cleaned_content=content[:5000] if content else "",
            relevance_score=llm_score,
            relevance_reason=reason,
            is_relevant=llm_score >= self.config.evidence_relevance_threshold,
            publisher=domain,
            published_date=None,
            supporting_excerpts=[ref.snippet[:500]] if ref.snippet else [],
            tavily_score=None,
            is_primary_source=is_primary,
        )

    def _llm_check_relevance(
        self,
        query: str,
        ref: Reference,
        content: str,
    ) -> tuple[float, str]:
        """使用 LLM 检查相关性"""
        prompt = RELEVANCE_CHECK_PROMPT.format(
            query=query,
            title=ref.title,
            snippet=ref.snippet[:1000] if ref.snippet else "",
            content=content[:3000] if content else "",
        )

        try:
            response = self.llm.invoke(prompt)
            response_text = str(getattr(response, "content", response))
            result = self._parse_json_response(response_text)

            score = float(result.get("score", 0.5))
            reason = str(result.get("reason", ""))

            return max(0.0, min(1.0, score)), reason
        except Exception as e:
            print(f"[EvidenceChecker] 相关性检查失败: {e}")
            # 降级到简单关键词匹配
            return self._fallback_relevance_check(query, ref, content)

    def _fallback_relevance_check(
        self,
        query: str,
        ref: Reference,
        content: str,
    ) -> tuple[float, str]:
        """降级：简单关键词匹配"""
        query_lower = query.lower()
        title_lower = ref.title.lower()
        snippet_lower = (ref.snippet or "").lower()
        content_lower = content.lower()

        # 计算匹配关键词数量
        query_words = set(query_lower.split())
        match_count = 0
        for word in query_words:
            if len(word) > 2:  # 忽略太短的词
                if word in title_lower or word in snippet_lower or word in content_lower:
                    match_count += 1

        score = min(1.0, match_count / max(1, len(query_words)) * 0.8 + 0.2)
        return score, "基于关键词匹配"

    def _parse_json_response(self, text: str) -> dict[str, Any]:
        """尝试从文本中解析 JSON"""
        # 尝试找到 JSON 部分
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end+1])
            except Exception:
                pass

        # 如果失败，返回默认值
        return {"score": 0.5, "reason": "解析失败，使用默认分数"}

    # =========================================================================
    # 阶段 2: 事实核验
    # =========================================================================

    def check_evidence(
        self,
        query: str,
        evidence_list: list[Evidence],
    ) -> tuple[list[VerifiedClaim], list[str], list[str]]:
        """
        事实核验

        返回: (verified_claims, missing_information, conflicts)
        """
        if not evidence_list:
            return [], ["没有可用证据"], []

        # 提取关键声明
        claims = self._extract_claims(query, evidence_list)

        # 验证每个声明
        verified_claims = []
        conflicts = []
        missing_info = []

        for claim in claims[:self.config.evidence_max_claims_to_verify]:
            verified = self._verify_claim(claim, evidence_list)
            verified_claims.append(verified)

            if verified.verification_status == VerifiedClaim.STATUS_CONFLICTING:
                conflicts.append(f"声明冲突: {claim}")
            elif verified.verification_status == VerifiedClaim.STATUS_UNSUPPORTED:
                missing_info.append(f"无法验证: {claim}")

        return verified_claims, missing_info, conflicts

    def _extract_claims(self, query: str, evidence_list: list[Evidence]) -> list[str]:
        """从证据中提取关键声明"""
        prompt = EXTRACT_CLAIMS_PROMPT.format(
            query=query,
            evidence="\n\n".join([
                f"[证据 {i+1}]\n标题: {e.title}\n内容: {e.cleaned_content[:1000]}"
                for i, e in enumerate(evidence_list[:5])
            ]),
        )

        try:
            response = self.llm.invoke(prompt)
            response_text = str(getattr(response, "content", response))
            result = self._parse_json_response(response_text)
            return result.get("claims", [])
        except Exception as e:
            print(f"[EvidenceChecker] 提取声明失败: {e}")
            # 降级：简单处理
            return [f"关于 {query} 的信息"]

    def _verify_claim(self, claim: str, evidence_list: list[Evidence]) -> VerifiedClaim:
        """验证单个声明"""
        prompt = VERIFY_CLAIM_PROMPT.format(
            claim=claim,
            evidence="\n\n".join([
                f"[证据 {i+1}] (ID: {e.evidence_id})\n标题: {e.title}\n内容: {e.cleaned_content[:1000]}"
                for i, e in enumerate(evidence_list[:5])
            ]),
            allow_single_primary=str(self.config.evidence_allow_single_primary_source).lower(),
        )

        try:
            response = self.llm.invoke(prompt)
            response_text = str(getattr(response, "content", response))
            result = self._parse_json_response(response_text)

            status = result.get("status", VerifiedClaim.STATUS_PARTIALLY_VERIFIED)
            confidence = float(result.get("confidence", 0.5))
            evidence_ids = result.get("evidence_ids", [])
            conflict_desc = result.get("conflict_description")

            return VerifiedClaim(
                claim=claim,
                evidence_ids=evidence_ids,
                verification_status=status,
                confidence=confidence,
                conflict_description=conflict_desc,
                is_inference=result.get("is_inference", False),
            )
        except Exception as e:
            print(f"[EvidenceChecker] 验证声明失败: {e}")
            # 降级：部分验证
            return VerifiedClaim(
                claim=claim,
                evidence_ids=[e.evidence_id for e in evidence_list[:1]],
                verification_status=VerifiedClaim.STATUS_PARTIALLY_VERIFIED,
                confidence=0.5,
                is_inference=True,
            )


# =============================================================================
# Prompt Templates
# =============================================================================

RELEVANCE_CHECK_PROMPT = """你是一个相关性评估专家。请评估以下搜索结果与用户查询的相关性。

用户查询: {query}

搜索结果:
标题: {title}
摘要: {snippet}
内容: {content}

请从以下方面评估:
1. 内容是否与查询主题相关
2. 是否包含回答查询的有用信息
3. 是否为低质量或无关内容

请以 JSON 格式返回，只输出 JSON，不要其他内容:
{{
    "score": 0.0 到 1.0 之间的分数 (1.0 最相关),
    "reason": "简短说明评分理由"
}}
"""

EXTRACT_CLAIMS_PROMPT = """你是一个事实提取专家。请从以下证据中提取关键的事实声明。

用户查询: {query}

证据:
{evidence}

请提取 3-8 个关键声明，以 JSON 格式返回:
{{
    "claims": ["声明 1", "声明 2", ...]
}}

只输出 JSON，不要其他内容。
"""

VERIFY_CLAIM_PROMPT = """你是一个事实核验专家。请验证以下声明是否有证据支持。

待验证声明: {claim}

证据:
{evidence}

请分析:
1. 声明是否有证据直接支持
2. 是否有多个独立来源互相印证
3. 不同来源之间是否存在冲突
4. 来源是否为权威一手来源

验证状态定义:
- "verified": 有至少一个权威一手来源支持，或两个独立可靠来源互相印证
- "partially_verified": 有相关证据，但证据不完整
- "conflicting": 来源之间存在实质性冲突
- "unsupported": 没有证据能够直接支持

配置: allow_single_primary={allow_single_primary} (允许单一权威来源作为验证)

请以 JSON 格式返回:
{{
    "status": "verified" / "partially_verified" / "conflicting" / "unsupported",
    "confidence": 0.0 到 1.0 之间的置信度,
    "evidence_ids": ["支持该声明的证据 ID 列表"],
    "conflict_description": "如果存在冲突，请描述冲突内容，否则为 null",
    "is_inference": true / false (该声明是否为模型推断而非直接陈述)
}}

只输出 JSON，不要其他内容。
"""
