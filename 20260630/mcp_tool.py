import asyncio
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
import os

async def main():
    client = MultiServerMCPClient(
        {
            "math": {
                "transport": "stdio",  # Local subprocess communication
                "command": "python",
                # Absolute path to your math_server.py file
                "args": ["e:\\langchain\\math_server.py"],
            },
            "weather": {
                "transport": "http",  # HTTP-based remote server
                # Ensure you start your weather server on port 8000
                "url": "http://localhost:8000/mcp",
            }
        }
    )

    tools = await client.get_tools()
    model = ChatOpenAI(model="deepseek-chat", api_key=os.getenv("deepseek_api_key"),
    base_url="https://api.deepseek.com", temperature=0)
    agent = create_agent(
        model,
        tools
    )
    math_response = await agent.ainvoke(
        {"messages": [{"role": "user", "content": "what's (3 + 5) x 12?"}]}
    )
    weather_response = await agent.ainvoke(
        {"messages": [{"role": "user", "content": "what is the weather in nyc?"}]}
    )

    # 只打印最后的 AI 回答
    print("Math answer:", math_response["messages"][-1].content)
    print("Weather answer:", weather_response["messages"][-1].content)

if __name__ == "__main__":
    asyncio.run(main())