"""MCP 客户端：连接 search_server，把搜索工具挂到 Agent。

移植自 resume_project 的 mcp_tool.py。
search_server 未启动时调用会抛异常，调用方应 try/except 跳过。
"""
from langchain_mcp_adapters.client import MultiServerMCPClient

SEARCH_SERVER_URL = "http://localhost:8000/mcp"


async def load_search_tools():
    """连接 search_server，返回其暴露的工具列表。"""
    client = MultiServerMCPClient(
        {
            "search": {
                "transport": "http",
                "url": SEARCH_SERVER_URL,
            }
        }
    )
    return await client.get_tools()
