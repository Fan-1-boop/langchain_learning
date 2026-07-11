"""Search Orchestrator LangGraph 工作流节点"""
from __future__ import annotations

from typing import Any

from .state import SearchState, Reference
from .config import SearchOrchestratorConfig
from .providers import (
    TavilySearchProvider,
    FirecrawlExtractor,
    CohereRerankProvider,
)
from .evidence_checker import EvidenceChecker, LLMProvider
from .citation_builder import CitationBuilder
from .utils import is_valid_url


class SearchNodes:
    """搜索工作流节点实现"""

    def __init__(
        self,
        config: SearchOrchestratorConfig,
        llm: LLMProvider,
    ):
        self.config = config
        self.llm = llm

        # 初始化 providers
        self.tavily = TavilySearchProvider(config.tavily_api_key) if config.tavily_api_key else None
        self.firecrawl = FirecrawlExtractor(config.firecrawl_api_key) if config.firecrawl_api_key else None
        self.cohere = CohereRerankProvider(config.cohere_api_key) if config.cohere_api_key else None

        # 初始化核心组件
        self.evidence_checker = EvidenceChecker(llm, config)
        self.citation_builder = CitationBuilder()

    # =========================================================================
    # 节点 1: 分析查询
    # =========================================================================

    def analyze_query(self, state: SearchState) -> SearchState:
        """分析用户查询

        普通搜索 vs 深度搜索:
        - 普通搜索: 使用原始查询，搜索 6 条结果
        - 深度搜索: 生成 2-3 个查询变体，搜索 10 条结果，做多轮验证
        """
        query = state["original_query"]
        mode = state.get("search_mode", "normal")

        print(f"[Query] 模式: {mode}")

        # 普通搜索：直接使用原始查询
        generated_queries = [query]

        # 深度搜索：生成查询变体
        if mode == "deep":
            print(f"[Query] 生成深度搜索查询变体...")
            generated_queries = self._generate_query_variants(query)
            print(f"[Query] 查询变体: {generated_queries}")

        return {
            **state,
            "generated_queries": generated_queries,
        }

    def _generate_query_variants(self, query: str) -> list[str]:
        """生成查询变体（用于深度搜索）"""
        # 首先尝试用 LLM 生成
        try:
            variants = self._generate_variants_with_llm(query)
            if variants and len(variants) >= 2:
                return variants
        except Exception as e:
            print(f"[Query] LLM 生成变体失败: {e}")

        # 降级到简单的启发式规则
        variants = self._generate_variants_heuristic(query)
        return variants

    def _generate_variants_with_llm(self, query: str) -> list[str]:
        """使用 LLM 生成查询变体"""
        prompt = f"""你是一个搜索查询优化专家。请为以下查询生成 2-3 个不同的搜索变体，
以获得更全面的搜索结果。查询: "{query}"

要求:
1. 变体应该从不同角度探索同一主题
2. 可以添加同义词、相关术语或更具体的描述
3. 保持语言一致（中文查询生成中文变体）
4. 每个变体应该是完整的搜索短语

请以 JSON 格式返回:
{{
    "variants": ["变体 1", "变体 2", "变体 3"]
}}
"""
        response = self.llm.invoke(prompt)
        response_text = str(getattr(response, "content", response))

        # 解析 JSON
        try:
            import json
            start = response_text.find("{")
            end = response_text.rfind("}")
            if start >= 0 and end > start:
                data = json.loads(response_text[start:end+1])
                variants = data.get("variants", [])
                if variants:
                    # 确保原始查询也在列表中
                    if query not in variants:
                        variants.insert(0, query)
                    return variants
        except Exception as e:
            print(f"[Query] 解析 LLM 响应失败: {e}")

        return [query]

    def _generate_variants_heuristic(self, query: str) -> list[str]:
        """使用启发式规则生成查询变体"""
        variants = [query]

        # 简单规则：如果查询较短，可以添加"是什么"、"介绍"等
        if len(query) < 10:
            variants.append(f"{query} 介绍")
            variants.append(f"{query} 是什么")

        return variants

    # =========================================================================
    # 节点 2: 执行搜索
    # =========================================================================

    def execute_search(self, state: SearchState) -> SearchState:
        """执行搜索

        普通搜索 vs 深度搜索:
        - 普通搜索: 单次查询，最多 6 条结果
        - 深度搜索: 多查询变体，最多 10 条结果
        """
        mode = state.get("search_mode", "normal")
        generated_queries = state.get("generated_queries", [state["original_query"]])

        # 根据模式确定参数
        if mode == "deep":
            max_results = state.get("max_results", self.config.deep_search_max_results)
        else:
            max_results = state.get("max_results", self.config.default_max_results)

        print(f"[Search] 模式: {mode}, 查询数: {len(generated_queries)}, 目标结果数: {max_results}")

        all_results: list[Reference] = []
        fallback_used = False

        # 对每个查询执行搜索
        for query in generated_queries:
            results: list[Reference] = []

            # 优先使用 Tavily
            if self.tavily and self.config.tavily_api_key:
                try:
                    print(f"[Search] 搜索: {query}")
                    results = self.tavily.search(query, max_results=max_results)
                except Exception as e:
                    print(f"[Search] Tavily 失败: {e}")
                    if self.config.allow_ddgs_fallback:
                        print("[Search] 降级到 DDGS")
                        results = self._search_with_ddgs(query, max_results)
                        fallback_used = True
            else:
                # 没有 Tavily，直接使用 DDGS
                if self.config.allow_ddgs_fallback:
                    print(f"[Search] 使用 DDGS 搜索: {query}")
                    results = self._search_with_ddgs(query, max_results)
                    fallback_used = True

            all_results.extend(results)

        print(f"[Search] 总共获取 {len(all_results)} 条结果")

        return {
            **state,
            "raw_results": all_results,
            "filtered_results": all_results,
            "fallback_used": fallback_used,
            "search_round": 1,
        }

    def _search_with_ddgs(self, query: str, max_results: int) -> list[Reference]:
        """使用 DDGS 搜索（降级方案）"""
        try:
            from mcp_tools.search_core import search_web
            return search_web(query, max_results=max_results)
        except Exception as e:
            print(f"[Search] DDGS 也失败: {e}")
            return []

    # =========================================================================
    # 节点 3: 合并去重
    # =========================================================================

    def merge_and_deduplicate(self, state: SearchState) -> SearchState:
        """合并去重搜索结果"""
        raw_results = state.get("raw_results", [])

        # 按 URL 去重
        seen_urls = set()
        unique_results = []

        for ref in raw_results:
            if ref.url and ref.url not in seen_urls and is_valid_url(ref.url):
                seen_urls.add(ref.url)
                unique_results.append(ref)

        return {
            **state,
            "filtered_results": unique_results,
        }

    # =========================================================================
    # 节点 3.5: 语义重排（Cohere）
    # =========================================================================

    def rerank(self, state: SearchState) -> SearchState:
        """使用 Cohere 语义重排搜索结果（若已配置）。

        放在抓正文之前，让最相关的结果排在前面，这样后续只抓取排名靠前的几页即可。
        没有配置 Cohere 或重排失败时保持原顺序，不影响流程。
        """
        results = state.get("filtered_results", [])
        if not self.cohere or not results:
            return state

        query = state["original_query"]
        documents = [f"{ref.title}\n{ref.snippet or ''}" for ref in results]
        try:
            ranked = self.cohere.rerank(query, documents)
            reordered = [results[idx] for idx, _ in ranked]
            print(f"[Rerank] 重排 {len(reordered)} 条结果")
            return {**state, "filtered_results": reordered}
        except Exception as e:
            print(f"[Rerank] 重排失败，保持原顺序: {e}")
            return state

    # =========================================================================
    # 节点 4: 提取内容
    # =========================================================================

    def extract_content(self, state: SearchState) -> SearchState:
        """提取正文内容

        普通搜索 vs 深度搜索:
        - 普通搜索: 最多提取 2 页
        - 深度搜索: 最多提取 4 页，每页字符数更多
        """
        mode = state.get("search_mode", "normal")
        results = state.get("filtered_results", [])
        query = state["original_query"]

        contents: dict[str, str] = {}

        if not self.firecrawl or not self.config.firecrawl_api_key:
            print("[Extract] 没有 Firecrawl，跳过正文提取")
            return {**state, "errors": ["Firecrawl 未配置"]}

        # 根据模式确定参数
        if mode == "deep":
            max_pages = min(len(results), 4)  # 深度搜索提取更多页面
            max_chars = self.config.firecrawl_total_max_chars * 1.5  # 允许更多内容
        else:
            max_pages = min(len(results), self.config.firecrawl_max_pages)
            max_chars = self.config.firecrawl_total_max_chars

        print(f"[Extract] 模式: {mode}, 提取页面数: {max_pages}")

        for ref in results[:max_pages]:
            print(f"[Extract] 提取: {ref.url}")
            try:
                raw_markdown = self.firecrawl.extract_markdown(ref.url)
                if raw_markdown:
                    cleaned = self.firecrawl.clean_and_extract_relevant(
                        raw_markdown,
                        query,
                        max_chars=int(max_chars),
                    )
                    contents[ref.url] = cleaned
            except Exception as e:
                print(f"[Extract] 提取失败: {ref.url} - {e}")
                continue

        print(f"[Extract] 成功提取 {len(contents)} 页")

        # 将提取的内容存入 state
        state["_extracted_contents"] = contents

        return state

    # =========================================================================
    # 节点 5: 相关性检查
    # =========================================================================

    def check_relevance(self, state: SearchState) -> SearchState:
        """检查相关性"""
        results = state.get("filtered_results", [])
        query = state["original_query"]
        contents = state.get("_extracted_contents", {})

        print(f"[Relevance] 检查 {len(results)} 条结果的相关性...")
        evidence_list = self.evidence_checker.check_relevance(query, results, contents)

        print(f"[Relevance] 保留 {len([e for e in evidence_list if e.is_relevant])} 条相关结果")

        return {
            **state,
            "evidence": evidence_list,
        }

    # =========================================================================
    # 节点 6: 证据检查
    # =========================================================================

    def check_evidence(self, state: SearchState) -> SearchState:
        """检查证据"""
        evidence_list = state.get("evidence", [])
        query = state["original_query"]

        print(f"[Evidence] 检查证据...")
        verified_claims, missing_info, conflicts = self.evidence_checker.check_evidence(
            query, evidence_list
        )

        print(f"[Evidence] 验证了 {len(verified_claims)} 个声明")

        return {
            **state,
            "verified_claims": verified_claims,
            "missing_information": missing_info,
            "conflicts": conflicts,
        }

    # =========================================================================
    # 节点 7: 构建引用
    # =========================================================================

    def build_citations(self, state: SearchState) -> SearchState:
        """构建引用"""
        evidence_list = state.get("evidence", [])
        verified_claims = state.get("verified_claims", [])

        citations = self.citation_builder.build_citations(evidence_list, verified_claims)

        return {
            **state,
            "citations": citations,
        }

    # =========================================================================
    # 节点 8: 返回结果
    # =========================================================================

    def return_result(self, state: SearchState) -> SearchState:
        """准备最终返回结果"""
        # 这个节点主要是整理，实际在 orchestrator 中构建 SearchResponse
        return state
