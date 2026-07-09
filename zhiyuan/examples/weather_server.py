"""天气查询 MCP 服务器（非核心，仅作模板）。

移植自 resume_project 的 weather_mcp.py。
启动：python examples/weather_server.py  （streamable-http，端口 8001）
"""
from fastmcp import FastMCP

mcp = FastMCP("Weather")


@mcp.tool()
async def get_weather(location: str) -> str:
    """Get weather for location."""
    return "It's always sunny in New York"


if __name__ == "__main__":
    mcp.run(transport="streamable-http", port=8001)
