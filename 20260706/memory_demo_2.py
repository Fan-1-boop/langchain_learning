import os
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage

# 使用Checkpointer记住对话
from langgraph.checkpoint.memory import InMemorySaver

# 创建一个内存CheckPointer，用于保存对话状态
checkpointer=InMemorySaver()

model=init_chat_model(
    base_url="https://api.deepseek.com",
    api_key=os.getenv("deepseek_api_key"),
    model="deepseek-chat",
    temperature=0,
    model_provider="openai"
)
agent=create_agent(
    model=model,
    system_prompt="你是jcfan友好的助手。",
    checkpointer=checkpointer
)

# 使用thread_id来标识不同的对话线程
config={"configurable":{"thread_id":"user-001"}}

# 第一轮对话
result1=agent.invoke(
    {
        "messages":[HumanMessage(content="你好，我叫小明,我在学python")]
    },
            config=config,
)
print(f"第一轮：{result1['messages'][-1].content}")

result2=agent.invoke(
    {
        "messages":[HumanMessage(content="我叫什么名字？我在学什么？")]
    },
            config=config,
)
print(f"第二轮：{result2['messages'][-1].content}")
