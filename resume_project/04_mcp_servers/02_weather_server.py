"""
MCP 天气服务器
演示使用 FastMCP 创建 HTTP 传输的 MCP 服务器
"""

from fastmcp import FastMCP


# 创建 MCP 服务器
mcp = FastMCP("Weather")


# 模拟天气数据
WEATHER_DATA = {
    "北京": {"temp": 25, "condition": "晴", "humidity": 45},
    "上海": {"temp": 28, "condition": "多云", "humidity": 60},
    "广州": {"temp": 32, "condition": "小雨", "humidity": 75},
    "深圳": {"temp": 30, "condition": "阴", "humidity": 70},
    "杭州": {"temp": 26, "condition": "晴", "humidity": 50},
    "成都": {"temp": 24, "condition": "多云", "humidity": 65},
    "北京": {"temp": 25, "condition": "晴", "humidity": 45},
    "纽约": {"temp": 22, "condition": "晴", "humidity": 50},
    "伦敦": {"temp": 18, "condition": "小雨", "humidity": 80},
    "东京": {"temp": 26, "condition": "多云", "humidity": 55},
}


@mcp.tool()
async def get_weather(location: str) -> str:
    """
    获取指定城市的天气信息

    Args:
        location: 城市名称

    Returns:
        天气信息字符串
    """
    location = location.strip()

    if location in WEATHER_DATA:
        data = WEATHER_DATA[location]
        return f"""
{location} 天气预报：
温度：{data['temp']}°C
天气：{data['condition']}
湿度：{data['humidity']}%
        """.strip()
    else:
        available = ", ".join(WEATHER_DATA.keys())
        return f"抱歉，没有 {location} 的天气数据。\n可用城市：{available}"


@mcp.tool()
async def get_temperature(location: str) -> int:
    """
    获取指定城市的温度

    Args:
        location: 城市名称

    Returns:
        温度（摄氏度）
    """
    location = location.strip()
    if location in WEATHER_DATA:
        return WEATHER_DATA[location]["temp"]
    else:
        raise ValueError(f"没有 {location} 的天气数据")


@mcp.tool()
async def compare_weather(city1: str, city2: str) -> str:
    """
    比较两个城市的天气

    Args:
        city1: 第一个城市
        city2: 第二个城市

    Returns:
        天气对比信息
    """
    city1 = city1.strip()
    city2 = city2.strip()

    if city1 not in WEATHER_DATA:
        return f"没有 {city1} 的天气数据"
    if city2 not in WEATHER_DATA:
        return f"没有 {city2} 的天气数据"

    data1 = WEATHER_DATA[city1]
    data2 = WEATHER_DATA[city2]

    temp_diff = data1["temp"] - data2["temp"]

    return f"""
{city1} vs {city2} 天气对比：
{city1}: {data1['temp']}°C, {data1['condition']}, 湿度 {data1['humidity']}%
{city2}: {data2['temp']}°C, {data2['condition']}, 湿度 {data2['humidity']}%
温差：{abs(temp_diff)}°C，{city1}{'比' if temp_diff > 0 else '比' if temp_diff < 0 else '和'} {city2} {'更热' if temp_diff > 0 else '更凉' if temp_diff < 0 else '温度一样'}
    """.strip()


@mcp.tool()
async def list_cities() -> str:
    """
    列出所有支持的城市

    Returns:
        城市列表字符串
    """
    cities = list(WEATHER_DATA.keys())
    return "支持的城市：\n" + "\n".join(f"- {city}" for city in cities)


if __name__ == "__main__":
    print("=" * 60)
    print("MCP 天气服务器")
    print("=" * 60)
    print("\n可用工具：")
    print("- get_weather(location): 获取天气信息")
    print("- get_temperature(location): 获取温度")
    print("- compare_weather(city1, city2): 对比天气")
    print("- list_cities(): 列出所有城市")
    print("\n启动服务器（HTTP 方式）...")

    # 使用 HTTP 方式运行
    mcp.run(transport="streamable-http", port=8000)
