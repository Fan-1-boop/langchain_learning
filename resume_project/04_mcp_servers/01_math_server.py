"""
MCP 数学服务器
演示使用 FastMCP 创建简单的 MCP 服务器
"""

from fastmcp import FastMCP


# 创建 MCP 服务器
mcp = FastMCP("Math")


@mcp.tool()
def add(a: int, b: int) -> int:
    """
    加法运算

    Args:
        a: 第一个数
        b: 第二个数

    Returns:
        两数之和
    """
    return a + b


@mcp.tool()
def subtract(a: int, b: int) -> int:
    """
    减法运算

    Args:
        a: 被减数
        b: 减数

    Returns:
        两数之差
    """
    return a - b


@mcp.tool()
def multiply(a: int, b: int) -> int:
    """
    乘法运算

    Args:
        a: 第一个数
        b: 第二个数

    Returns:
        两数之积
    """
    return a * b


@mcp.tool()
def divide(a: int, b: int) -> float:
    """
    除法运算

    Args:
        a: 被除数
        b: 除数，不能为0

    Returns:
        两数之商
    """
    if b == 0:
        raise ValueError("除数不能为0")
    return a / b


@mcp.tool()
def power(base: int, exponent: int) -> int:
    """
    幂运算

    Args:
        base: 底数
        exponent: 指数

    Returns:
        base 的 exponent 次方
    """
    return base ** exponent


@mcp.tool()
def calculate(expression: str) -> float:
    """
    计算简单的数学表达式

    Args:
        expression: 数学表达式，如 "2 + 3 * 4"

    Returns:
        计算结果
    """
    try:
        # 安全的表达式计算
        allowed_chars = set("0123456789+-*/(). ")
        if not all(c in allowed_chars for c in expression):
            raise ValueError("表达式包含非法字符")

        result = eval(expression, {"__builtins__": {}}, {})
        return float(result)
    except Exception as e:
        raise ValueError(f"计算错误：{e}")


if __name__ == "__main__":
    print("=" * 60)
    print("MCP 数学服务器")
    print("=" * 60)
    print("\n可用工具：")
    print("- add(a, b): 加法")
    print("- subtract(a, b): 减法")
    print("- multiply(a, b): 乘法")
    print("- divide(a, b): 除法")
    print("- power(base, exponent): 幂运算")
    print("- calculate(expression): 表达式计算")
    print("\n启动服务器...")

    # 使用 stdio 方式运行
    mcp.run(transport="stdio")
