"""数学工具 MCP 服务器（非核心，仅作"如何加一个 MCP 工具"的模板）。

移植自 resume_project 的 math_server.py。
启动：python examples/math_server.py  （stdio 传输）
"""
from fastmcp import FastMCP

mcp = FastMCP("Math")


@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two numbers"""
    return a + b


@mcp.tool()
def multiply(a: int, b: int) -> int:
    """Multiply two numbers"""
    return a * b


if __name__ == "__main__":
    mcp.run(transport="stdio")
