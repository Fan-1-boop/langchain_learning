"""Shared web search core used by the CLI and the MCP wrapper."""
from __future__ import annotations

from typing import List

from qa.types import Reference


def search_web(query: str, max_results: int = 5) -> List[Reference]:
    """Run a DuckDuckGo text search and return normalized references."""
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



