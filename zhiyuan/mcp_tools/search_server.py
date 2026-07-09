"""联网搜索 MCP 服务器：web_search 快查 + deep_research 研究报告。

移植自 resume_project 的 deepagent.py。
启动：python mcp_tools/search_server.py  （streamable-http，端口 8000）
"""
from pathlib import Path
import sys

from fastmcp import FastMCP

if __package__ in (None, ""):
    sys.path.append(str(Path(__file__).resolve().parents[1]))

from mcp_tools.search_core import deep_research_report, web_search_payload

mcp = FastMCP("ZhiYuanSearch")


@mcp.tool()
def web_search(query: str, max_results: int = 5) -> dict:
    """用 DuckDuckGo 快速搜索，返回结构化结果。

    Args:
        query: 搜索关键词。
        max_results: 最多返回条数。
    """
    return web_search_payload(query, max_results=max_results)


@mcp.tool()
def deep_research(query: str) -> str:
    """对复杂问题做深度研究并写一份报告。

    TODO: 接入 deepagents 的 create_deep_agent 做多轮"搜索-综合-再搜索"。
    当前先用 web_search 汇总，给出可读的初步报告。
    """
    return deep_research_report(query, max_results=8)


if __name__ == "__main__":
    mcp.run(transport="streamable-http", port=8000)
