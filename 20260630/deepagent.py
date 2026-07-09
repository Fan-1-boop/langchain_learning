from typing import Literal
import os
from ddgs import DDGS
from deepagents import create_deep_agent
from langchain_openai import ChatOpenAI

# 定义搜索工具
def internet_search(
    query: str,
    max_results: int = 5,
    topic: Literal["general", "news", "finance"] = "general",
    include_raw_content: bool = False,
):
    """Run a web search using DuckDuckGo"""
    results = DDGS().text(query, max_results=max_results)
    # 格式化返回结果，保持与 Tavily 类似的结构
    formatted_results = {
        "query": query,
        "results": [
            {
                "title": r.get("title", ""),
                "url": r.get("href", ""),
                "content": r.get("body", "")
            }
            for r in results
        ]
    }
    return formatted_results

# System prompt to steer the agent to be an expert researcher
research_instructions = """You are an expert researcher. Your job is to conduct thorough research and then write a polished report.

You have access to an internet search tool as your primary means of gathering information.

## `internet_search`

Use this to run an internet search for a given query. You can specify the max number of results to return, the topic, and whether raw content should be included.
"""

# 创建 DeepSeek 模型实例
model = ChatOpenAI(
    model="deepseek-chat",
    api_key=os.getenv("deepseek_api_key"),
    base_url="https://api.deepseek.com"
)

agent = create_deep_agent(
    model=model,
    tools=[internet_search],
    system_prompt=research_instructions,
)

result = agent.invoke({"messages": [{"role": "user", "content": "What is langgraph?"}]})

# Print the agent's response
print(result["messages"][-1].content)