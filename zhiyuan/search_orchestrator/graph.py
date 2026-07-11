"""Search Orchestrator LangGraph 工作流"""
from __future__ import annotations

from langgraph.graph import StateGraph, END, START

from .state import SearchState
from .config import SearchOrchestratorConfig
from .nodes import SearchNodes
from .evidence_checker import LLMProvider


def build_search_graph(
    config: SearchOrchestratorConfig,
    llm: LLMProvider,
) -> StateGraph:
    """构建搜索工作流图"""
    nodes = SearchNodes(config, llm)

    graph = StateGraph(SearchState)

    # 添加节点
    graph.add_node("analyze_query", nodes.analyze_query)
    graph.add_node("execute_search", nodes.execute_search)
    graph.add_node("merge_and_deduplicate", nodes.merge_and_deduplicate)
    graph.add_node("rerank", nodes.rerank)
    graph.add_node("extract_content", nodes.extract_content)
    graph.add_node("check_relevance", nodes.check_relevance)
    graph.add_node("check_evidence", nodes.check_evidence)
    graph.add_node("build_citations", nodes.build_citations)
    graph.add_node("return_result", nodes.return_result)

    # 添加边
    graph.add_edge(START, "analyze_query")
    graph.add_edge("analyze_query", "execute_search")
    graph.add_edge("execute_search", "merge_and_deduplicate")
    graph.add_edge("merge_and_deduplicate", "rerank")
    graph.add_edge("rerank", "extract_content")
    graph.add_edge("extract_content", "check_relevance")
    graph.add_edge("check_relevance", "check_evidence")
    graph.add_edge("check_evidence", "build_citations")
    graph.add_edge("build_citations", "return_result")
    graph.add_edge("return_result", END)

    return graph.compile()
