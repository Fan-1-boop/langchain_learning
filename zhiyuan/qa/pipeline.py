"""Public QA orchestrator facade backed by the Agentic RAG graph."""
from __future__ import annotations

from typing import Callable, List, Optional, Protocol

from config import (
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
    Settings,
)
from qa.agentic_graph import AgenticRagGraph, ScoredDocumentLike
from qa.types import AnswerResult, Reference, SaveCandidate, WebSearchResult


class StoreLike(Protocol):
    def retrieve(self, query: str) -> List[ScoredDocumentLike]:
        ...

    def add_save_candidate(self, candidate: SaveCandidate) -> str:
        ...


class LlmLike(Protocol):
    def invoke(self, prompt: str):
        ...


class AnswerOrchestrator:
    """Stable QA service API used by the CLI."""

    def __init__(
        self,
        store: Optional[StoreLike] = None,
        search_fn: Optional[Callable[[str, int], List[Reference]]] = None,
        llm: Optional[LlmLike] = None,
        settings: Optional[Settings] = None,
    ):
        self.settings = settings or Settings()
        self.store = store or self._default_store()
        self._base_search_fn = search_fn or self._default_search
        self.llm = llm or self._default_llm()
        # 初始使用 normal 模式
        self.search_fn = self._base_search_fn
        self.rag_graph = AgenticRagGraph(
            store=self.store,
            search_fn=self.search_fn,
            llm=self.llm,
            settings=self.settings,
        )

    def answer(self, question: str, enable_web_search: bool = True, search_mode: str = "normal") -> AnswerResult:
        """回答问题

        参数:
            question: 用户问题
            enable_web_search: 是否启用联网搜索
            search_mode: 搜索模式 ("normal" 或 "deep")
        """
        # 动态创建带模式的 search_fn
        def search_with_mode(query: str, max_results: int) -> WebSearchResult:
            # 直接调用搜索编排器，拿回完整的核验结果（已验证声明/冲突/缺失信息），
            # 而不是走会丢弃这些信息的 search_web 薄包装。
            from search_orchestrator import get_search_orchestrator
            from qa.answer_generator import VerifiedClaim as GenVerifiedClaim

            response = get_search_orchestrator().search(
                query, max_results=max_results, mode=search_mode
            )
            return WebSearchResult(
                references=response.references,
                verified_claims=[
                    GenVerifiedClaim(
                        claim=vc.claim,
                        evidence_ids=vc.evidence_ids,
                        verification_status=vc.verification_status,
                        confidence=vc.confidence,
                        conflict_description=vc.conflict_description,
                        is_inference=vc.is_inference,
                    )
                    for vc in response.verified_claims
                ],
                conflicts=response.conflicts,
                missing_info=response.missing_information,
                fallback_used=response.fallback_used,
            )

        # 更新 graph 的 search_fn
        self.rag_graph.search_fn = search_with_mode
        return self.rag_graph.answer(question, enable_web_search=enable_web_search)

    def save_candidate(self, candidate: SaveCandidate) -> str:
        return self.store.add_save_candidate(candidate)

    def _default_store(self) -> StoreLike:
        from kb.store import ChromaKnowledgeStore

        return ChromaKnowledgeStore(settings=self.settings)

    def _default_search(self, query: str, max_results: int) -> WebSearchResult:
        from mcp_tools.search_core import search_web

        refs = search_web(query, max_results=max_results)
        return WebSearchResult(references=refs)

    def _default_llm(self) -> LlmLike:
        from langchain.chat_models import init_chat_model

        return init_chat_model(
            model=DEEPSEEK_MODEL,
            api_key=DEEPSEEK_API_KEY,
            base_url=DEEPSEEK_BASE_URL,
            model_provider="openai",
            temperature=0,
        )

