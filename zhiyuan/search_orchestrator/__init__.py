"""Search Orchestrator - 知源项目的下一代联网搜索编排器

基于 LangGraph 工作流，集成:
- Tavily Search (主要搜索引擎)
- Firecrawl (正文提取)
- Cohere Rerank (语义重排)
- Evidence Checker (两阶段证据检查)
- 引用生成 (正文编号 + 文末来源)
- DDGS 降级 (备用搜索)
"""

from .orchestrator import SearchOrchestrator, get_search_orchestrator
from .config import SearchOrchestratorConfig
from .state import (
    Evidence,
    VerifiedClaim,
    Citation,
    SearchResponse,
    SearchState,
)

__all__ = [
    "SearchOrchestrator",
    "get_search_orchestrator",
    "SearchOrchestratorConfig",
    "Evidence",
    "VerifiedClaim",
    "Citation",
    "SearchResponse",
    "SearchState",
]
