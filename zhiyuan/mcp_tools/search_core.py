"""Shared web search core used by the CLI and the MCP wrapper.

支持新旧两种搜索方式:
- 新方式: SearchOrchestrator (Tavily + Firecrawl + Cohere + Evidence Checker)
- 旧方式: DDGS (降级备选)
"""
from __future__ import annotations

from typing import List

from qa.types import Reference


# 全局开关: 是否启用 SearchOrchestrator
_USE_SEARCH_ORCHESTRATOR = True


def search_web(query: str, max_results: int = 5, search_mode: str = "normal") -> List[Reference]:
    """Run a web search and return normalized references.

    优先使用 SearchOrchestrator，失败时降级到 DDGS。

    参数:
        query: 搜索查询
        max_results: 最大结果数
        search_mode: "normal" 或 "deep"
    """
    if _USE_SEARCH_ORCHESTRATOR:
        try:
            return _search_with_orchestrator(query, max_results, search_mode)
        except Exception as e:
            print(f"[SearchCore] SearchOrchestrator 失败，降级到 DDGS: {e}")

    # 降级到旧的 DDGS 搜索
    return _search_with_ddgs(query, max_results)


def _search_with_orchestrator(query: str, max_results: int = 5, search_mode: str = "normal") -> List[Reference]:
    """使用 SearchOrchestrator 搜索"""
    from search_orchestrator import get_search_orchestrator

    orchestrator = get_search_orchestrator()
    response = orchestrator.search(query, max_results=max_results, mode=search_mode)
    return response.references


def _search_with_ddgs(query: str, max_results: int = 5) -> List[Reference]:
    """使用 DDGS 搜索 (降级备选)"""
    from ddgs import DDGS

    refs: List[Reference] = []
    try:
        # 尝试中文搜索
        results = DDGS().text(query, region="cn-zh", max_results=max_results)
        for item in results:
            refs.append(
                Reference(
                    title=item.get("title", ""),
                    url=item.get("href", ""),
                    snippet=item.get("body", ""),
                )
            )
    except Exception:
        # 如果失败，尝试不带区域参数
        try:
            results = DDGS().text(query, max_results=max_results)
            for item in results:
                refs.append(
                    Reference(
                        title=item.get("title", ""),
                        url=item.get("href", ""),
                        snippet=item.get("body", ""),
                    )
                )
        except Exception:
            pass
    return refs


def web_search_payload(query: str, max_results: int = 5) -> dict:
    """Return the legacy MCP-compatible web_search payload."""
    refs = search_web(query, max_results=max_results)
    return {
        "query": query,
        "results": [
            {
                "title": ref.title,
                "url": ref.url,
                "content": ref.snippet,
            }
            for ref in refs
        ],
    }
