"""Search Orchestrator 主接口"""
from __future__ import annotations

from typing import Optional

from .state import (
    SearchState,
    SearchResponse,
    Evidence,
    VerifiedClaim,
    Citation,
    Reference,
)
from .config import SearchOrchestratorConfig
from .graph import build_search_graph
from .citation_builder import CitationBuilder
from .evidence_checker import LLMProvider


class SearchOrchestrator:
    """搜索编排器主接口

    支持两种搜索模式:

    1. "normal" (普通搜索)
       - 单次查询，快速返回
       - 最多 6 条结果，2 页内容
       - 适用于简单问题

    2. "deep" (深度搜索)
       - LLM 生成 2-3 个查询变体
       - 最多 10 条结果，4 页内容
       - 适用于复杂研究

    3. "auto" (自动选择，默认)
       - 当前默认使用 "normal"
       - 未来可扩展为根据查询复杂度自动选择
    """

    def __init__(
        self,
        config: Optional[SearchOrchestratorConfig] = None,
        llm: Optional[LLMProvider] = None,
    ):
        self.config = config or SearchOrchestratorConfig.from_env()
        self.llm = llm or self._default_llm()
        self.graph = build_search_graph(self.config, self.llm)
        self.citation_builder = CitationBuilder()

    def search(
        self,
        query: str,
        *,
        max_results: Optional[int] = None,
        mode: str = "auto",  # "auto" / "normal" / "deep"
        extract_content: Optional[bool] = None,
    ) -> SearchResponse:
        """
        执行搜索

        参数:
            query: 搜索查询
            max_results: 最大结果数 (None 表示使用模式默认值)
            mode: 搜索模式 ("auto" / "normal" / "deep")
            extract_content: 是否提取正文 (None 表示使用默认配置)

        返回:
            SearchResponse - 包含搜索结果、证据、引用等

        示例:
            >>> orchestrator = SearchOrchestrator()
            >>> # 普通搜索
            >>> response = orchestrator.search("什么是 Python", mode="normal")
            >>> # 深度搜索
            >>> response = orchestrator.search("比较 React 和 Vue", mode="deep")
        """
        # 确定模式
        if mode == "auto":
            mode = "normal"

        # 确定是否提取内容
        if extract_content is None:
            extract_content = bool(self.config.firecrawl_api_key)

        # 初始化状态
        initial_state: SearchState = {
            "original_query": query,
            "search_mode": mode,
            "max_results": max_results or self.config.default_max_results,
            "extract_content": extract_content,
            "generated_queries": [],
            "raw_results": [],
            "filtered_results": [],
            "evidence": [],
            "verified_claims": [],
            "citations": [],
            "missing_information": [],
            "conflicts": [],
            "search_round": 0,
            "errors": [],
            "fallback_used": False,
        }

        # 执行图
        try:
            final_state = self.graph.invoke(initial_state)
        except Exception as e:
            print(f"[SearchOrchestrator] 工作流执行失败: {e}")
            # 降级到简单搜索
            return self._fallback_search(query, max_results, str(e))

        # 构建响应
        return self._build_response(final_state)

    async def asearch(
        self,
        query: str,
        *,
        max_results: Optional[int] = None,
        mode: str = "auto",
        extract_content: Optional[bool] = None,
    ) -> SearchResponse:
        """异步搜索 (简单的线程包装，可优化为真正的异步)"""
        import asyncio
        return await asyncio.to_thread(
            self.search,
            query,
            max_results=max_results,
            mode=mode,
            extract_content=extract_content,
        )

    def _build_response(self, state: SearchState) -> SearchResponse:
        """从最终状态构建响应"""
        evidence_list = state.get("evidence", [])
        verified_claims = state.get("verified_claims", [])
        citations = state.get("citations", [])
        fallback_used = state.get("fallback_used", False)

        # 转换为 Reference 列表
        references = self.citation_builder.convert_to_references(evidence_list)

        return SearchResponse(
            query=state["original_query"],
            references=references,
            evidence=evidence_list,
            verified_claims=verified_claims,
            citations=citations,
            missing_information=state.get("missing_information", []),
            conflicts=state.get("conflicts", []),
            provider_used="ddgs_fallback" if fallback_used else "tavily",
            fallback_used=fallback_used,
            search_rounds=state.get("search_round", 1),
            mode=state.get("search_mode", "normal"),
        )

    def _fallback_search(
        self,
        query: str,
        max_results: Optional[int],
        error: str,
    ) -> SearchResponse:
        """降级到最简单的搜索"""
        print(f"[SearchOrchestrator] 使用降级搜索")

        try:
            from mcp_tools.search_core import search_web
            references = search_web(query, max_results or self.config.default_max_results)
        except Exception as e:
            print(f"[SearchOrchestrator] 降级搜索也失败: {e}")
            references = []

        return SearchResponse(
            query=query,
            references=references,
            evidence=[],
            verified_claims=[],
            citations=[],
            missing_information=[],
            conflicts=[error],
            provider_used="ddgs_fallback",
            fallback_used=True,
            search_rounds=1,
            mode="normal",
        )

    def _default_llm(self) -> LLMProvider:
        """默认 LLM（使用项目现有的 LLM）"""
        try:
            from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL
            from langchain.chat_models import init_chat_model

            return init_chat_model(
                model=DEEPSEEK_MODEL,
                api_key=DEEPSEEK_API_KEY,
                base_url=DEEPSEEK_BASE_URL,
                model_provider="openai",
                temperature=0,
            )
        except Exception as e:
            print(f"[SearchOrchestrator] 无法初始化默认 LLM: {e}")
            # 返回一个简单的 mock
            class MockLLM:
                def invoke(self, prompt: str):
                    return type('Response', (), {'content': '{"score": 0.5, "reason": "mock"}'})()
            return MockLLM()


# 全局单例
_global_orchestrator: Optional[SearchOrchestrator] = None


def get_search_orchestrator(
    config: Optional[SearchOrchestratorConfig] = None,
    llm: Optional[LLMProvider] = None,
) -> SearchOrchestrator:
    """获取搜索编排器单例"""
    global _global_orchestrator
    if _global_orchestrator is None:
        _global_orchestrator = SearchOrchestrator(config=config, llm=llm)
    return _global_orchestrator
