"""
MCP 客户端示例
演示如何使用 LangChain MCP Adapter 调用 MCP 服务器
"""

import asyncio
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
import os


async def run_mcp_client():
    """运行 MCP 客户端"""
    print("=" * 60)
    print("MCP 客户端演示")
    print("=" * 60)

    # 配置 MCP 服务器
    client = MultiServerMCPClient({
        "math": {
            "transport": "stdio",
            "command": "python",
            "args": ["01_math_server.py"],  # 假设 math_server.py 在同一目录
        },
        # 可以添加更多 MCP 服务器
        # "weather": {
        #     "transport": "http",
        #     "url": "http://localhost:8000/mcp",
        # }
    })

    # 获取工具
    print("\n正在连接 MCP 服务器...")
    tools = await client.get_tools()
    print(f"已加载 {len(tools)} 个工具")
    for tool in tools:
        print(f"  - {tool.name}: {tool.description}")

    # 创建 Agent
    print("\n正在创建 Agent...")
    model = ChatOpenAI(
        model="deepseek-chat",
        api_key=os.getenv("deepseek_api_key"),
        base_url="https://api.deepseek.com",
        temperature=0
    )

    agent = create_agent(
        model=model,
        tools=tools
    )

    # 测试数学计算
    print("\n--- 测试数学计算 ---")
    questions = [
        "计算 25 + 37 等于多少？",
        "12 的平方是多少？",
        "计算 (3 + 5) * 4",
    ]

    for question in questions:
        print(f"\n问题：{question}")
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": question}]}
        )
        print(f"回答：{result['messages'][-1].content}")

    # 关闭客户端
    await client.close()


class MCPClientWrapper:
    """MCP 客户端封装类"""

    def __init__(self, server_configs: dict = None):
        """
        初始化 MCP 客户端

        Args:
            server_configs: MCP 服务器配置字典
                {
                    "server_name": {
                        "transport": "stdio" 或 "http",
                        ... 其他配置
                    }
                }
        """
        self.server_configs = server_configs or {}
        self.client = None
        self.tools = None
        self.agent = None

    async def connect(self):
        """连接到 MCP 服务器"""
        self.client = MultiServerMCPClient(self.server_configs)
        self.tools = await self.client.get_tools()
        return self.tools

    async def create_agent(
        self,
        model_name: str = "deepseek-chat",
        system_prompt: str = "你是一个有用的助手。"
    ):
        """创建使用 MCP 工具的 Agent"""
        if self.tools is None:
            await self.connect()

        model = ChatOpenAI(
            model=model_name,
            api_key=os.getenv("deepseek_api_key"),
            base_url="https://api.deepseek.com",
            temperature=0
        )

        self.agent = create_agent(
            model=model,
            tools=self.tools,
            system_prompt=system_prompt
        )

        return self.agent

    async def ask(self, question: str):
        """向 Agent 提问"""
        if self.agent is None:
            await self.create_agent()

        result = await self.agent.ainvoke(
            {"messages": [{"role": "user", "content": question}]}
        )

        return result['messages'][-1].content

    async def close(self):
        """关闭连接"""
        if self.client:
            await self.client.close()


def main():
    print("MCP 客户端使用示例")
    print("=" * 60)
    print("\n这个示例展示了如何：")
    print("1. 使用 MultiServerMCPClient 连接 MCP 服务器")
    print("2. 将 MCP 工具注册到 LangChain Agent")
    print("3. 使用 Agent 调用 MCP 工具")
    print("\n请确保先启动 MCP 服务器。")


if __name__ == "__main__":
    # 如果直接运行，启动异步演示
    try:
        asyncio.run(run_mcp_client())
    except Exception as e:
        print(f"运行出错：{e}")
        print("\n提示：请确保 MCP 服务器文件在同一目录下。")
        main()
