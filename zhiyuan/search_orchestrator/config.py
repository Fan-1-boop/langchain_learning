"""Search Orchestrator 配置"""
from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class SearchOrchestratorConfig:
    """搜索编排器配置

    普通搜索 vs 深度搜索对比:
    ┌─────────────────────┬────────────────────┬───────────────────┐
    │     特性           │    普通搜索       │    深度搜索      │
    ├─────────────────────┼────────────────────┼───────────────────┤
    │ 查询策略           │ 单次原始查询       │ 2-3 个查询变体    │
    │ 结果数量           │ 最多 6 条         │ 最多 10 条       │
    │ 提取页面数         │ 最多 2 页         │ 最多 4 页        │
    │ 内容长度           │ 8000 字符         │ 12000 字符       │
    │ 证据检查深度       │ 标准检查          │ 更细致验证       │
    └─────────────────────┴────────────────────┴───────────────────┘
    """
    # 基础配置
    enabled: bool = True
    default_max_results: int = 6
    default_mode: str = "normal"  # "normal" / "deep"

    # Evidence Checker 配置
    evidence_relevance_threshold: float = 0.60
    evidence_min_sources_for_critical_claim: int = 2
    evidence_max_results_to_check: int = 8
    evidence_max_claims_to_verify: int = 10
    evidence_allow_single_primary_source: bool = True

    # Firecrawl 配置 - 普通搜索默认
    firecrawl_max_chars_per_page: int = 4000
    firecrawl_total_max_chars: int = 8000
    firecrawl_max_pages: int = 2

    # 深度搜索配置
    deep_search_max_rounds: int = 2
    deep_search_max_results: int = 10
    deep_search_max_pages: int = 4  # 深度搜索提取更多页面
    deep_search_total_max_chars: int = 12000  # 深度搜索允许更多内容

    # 降级配置
    allow_ddgs_fallback: bool = True

    # API 密钥
    tavily_api_key: str = ""
    cohere_api_key: str = ""
    firecrawl_api_key: str = ""

    @classmethod
    def from_env(cls) -> "SearchOrchestratorConfig":
        """从环境变量创建配置"""
        return cls(
            tavily_api_key=os.getenv("tavily-api", ""),
            cohere_api_key=os.getenv("cohere-api", ""),
            firecrawl_api_key=os.getenv("firecrawl-api", ""),
        )
