"""示例：使用 LangChain Tools 的 Agent 架构对比。"""
from __future__ import annotations

import json
from typing import Callable, List, Optional, Protocol, TypedDict

from langchain.tools import tool
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

from config import Settings
from qa.types import AnswerResult, Reference, SaveCandidate


# ==================== 定义 Tool ====================

@tool
def check_knowledge_base() -> str:
    """查看知识库中有哪些文档和内容。
    当用户询问知识库内容、有什么文档、知识库状态时使用此工具。
    """
    from check_kb import check_kb_contents, format_kb_summary
    return format_kb_summary(check_kb_contents())


@tool
def search_knowledge_base(query: str) -> str:
    """在知识库中检索相关内容。
    当用户询问具体知识问题时使用此工具。
    """
    # 这会连接到我们现有的 retrieve 逻辑
    return f"检索结果（模拟）: 关于 {query} 的相关内容"


# ==================== 对比：两种架构 ====================

class AgentState(TypedDict):
    question: str
    messages: List[dict]
    answer: str
    references: List[Reference]


class ToolBasedAgent:
    """
    方式二：基于 Tool 的 Agent - LLM 自主决策
    """

    def __init__(self, llm):
        self.llm = llm
        self.tools = [check_knowledge_base, search_knowledge_base]
        # 让 LLM 绑定工具，自主决定何时调用
        self.llm_with_tools = llm.bind_tools(self.tools)
        self.graph = self._build_graph()

    def _build_graph(self):
        graph = StateGraph(AgentState)

        graph.add_node("agent", self.call_agent)
        graph.add_node("tools", ToolNode(self.tools))

        graph.add_edge(START, "agent")
        graph.add_conditional_edges(
            "agent",
            self.should_continue,
            {"tools": "tools", END: END}
        )
        graph.add_edge("tools", "agent")

        return graph.compile()

    def call_agent(self, state: AgentState):
        """LLM 自主决定是否调用工具。"""
        response = self.llm_with_tools.invoke(state["question"])
        return {"messages": [response]}

    def should_continue(self, state: AgentState) -> str:
        """根据 LLM 回复决定是否需要调用工具。"""
        last_message = state["messages"][-1]
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "tools"
        return END


# ==================== 对比总结 ====================

COMPARISON = """
┌─────────────────────────────────────────────────────────────────────┐
│                    两种方式对比                                       │
├──────────────────────┬──────────────────────────────────────────────┤
│   当前方式（路由）    │        方式二（Tool 调用）                     │
├──────────────────────┼──────────────────────────────────────────────┤
│                      │                                              │
│ 关键词匹配           │ 语义理解 + LLM 自主决策                        │
│                      │                                              │
│ 确定命中，不会错     │ 可能误判（该调用不调用 / 不该调用却调用）        │
│                      │                                              │
│ 一次完成，无需 LLM   │ 可能需要多次 LLM 调用（思考 → 调用工具 → 回答）   │
│                      │                                              │
│ 简单快速             │ 更灵活，支持复杂流程                            │
│                      │                                              │
│ 无法组合动作         │ 可以"先看知识库，再回答问题"                      │
│                      │                                              │
└──────────────────────┴──────────────────────────────────────────────┘
"""

print(COMPARISON)
