from langgraph.checkpoint.memory import InMemorySaver
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage
import os

# 用InMemorySaver保存对话状态，适合演示和测试
checkpointer=InMemorySaver()

# 创建agent，使用DeepSeek的Chat模型
agent=create_agent(
    model=init_chat_model(
        model="deepseek-chat",
        api_key=os.getenv("deepseek_api_key"),
        base_url="https://api.deepseek.com",
        model_provider="openai",
        temperature=0
    ),
    system_prompt="你是一个友好的助手。",
    checkpointer=checkpointer,
)

# 定义对话的配置，指定线程ID为demo_3
config={"configurable":{"thread_id":"demo_3"}}

# 定义三轮对话的输入
questions=[
    "我叫小明",
    "我在学python",
    "帮我总结一下关于我的信息",
]

# 进行三轮对话，每轮对话后打印当前的消息数、下一步动作和回复内容。1 表示从 1 开始计数
for i,q in enumerate(questions,1):
    result=agent.invoke({"messages":[HumanMessage(content=q)]},config=config)

    state=agent.get_state(config)
    print(f"\n第{i}轮后：")

    # 方式1：用中括号直接取值（如果key不存在会报错）
    # messages = state.values['messages']  # 没有'messages'时会报错
    # 方式2：用get()方法（安全）
    # messages = state.values.get('messages', [])  # 没有'messages'时返回空列表[]
    print(f"消息数：{len(state.values.get('messages',[]))}")

    # 显示 Agent 的下一步动作（通常是空，表示等待用户输入）
    print(f"下一步：{state.next}")

    # 显示 Agent 的回复
    # result['messages'][-1] - 取最后一条消息（即 Agent 的回复）
    # [:80] - 只取前 80 个字符显示
    # 后面加 ... 表示有截断
    print(f"回复：{result['messages'][-1].content[:80]}...")




