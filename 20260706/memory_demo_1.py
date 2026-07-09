# 文件名：memory_demo_1.py
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.chat_history import BaseChatMessageHistory, InMemoryChatMessageHistory
from langchain_openai import ChatOpenAI
import os

# 1. 初始化模型
llm = ChatOpenAI(
    base_url="https://api.deepseek.com",
    api_key=os.getenv("deepseek_api_key"),
    model="deepseek-chat",
    temperature=0.7
)

# 2. 创建提示模板，包含历史占位符
prompt = ChatPromptTemplate.from_messages([
    ("system", "你是一个友好的助手。"),
    MessagesPlaceholder(variable_name="history"),  # 历史消息放这
    ("human", "{input}")
])

# 3. 基础链
chain = prompt | llm

# 4. 存储 session 的字典（实际项目可以用数据库）
store = {}

def get_session_history(session_id: str) -> BaseChatMessageHistory:
    if session_id not in store:
        store[session_id] = InMemoryChatMessageHistory()
    return store[session_id]

# 5. 用 RunnableWithMessageHistory 包装链
chain_with_history = RunnableWithMessageHistory(
    chain,
    get_session_history=get_session_history,
    input_messages_key="input",
    history_messages_key="history",
)

# 6. 测试一下！
print("=== 测试对话 1（用户 1）===")
response1 = chain_with_history.invoke(
    {"input": "我叫张三"},
    config={"configurable": {"session_id": "user_1"}}
)
print(f"AI: {response1.content}")

response2 = chain_with_history.invoke(
    {"input": "我叫什么？"},
    config={"configurable": {"session_id": "user_1"}}
)
print(f"AI: {response2.content}")

print("\n=== 测试对话 2（用户 2，独立记忆）===")
response3 = chain_with_history.invoke(
    {"input": "我叫李四"},
    config={"configurable": {"session_id": "user_2"}}
)
print(f"AI: {response3.content}")

response4 = chain_with_history.invoke(
    {"input": "我叫什么？"},
    config={"configurable": {"session_id": "user_2"}}
)
print(f"AI: {response4.content}")

print("\n=== 验证用户 1 的记忆还在 ===")
response5 = chain_with_history.invoke(
    {"input": "再说一次我叫什么？"},
    config={"configurable": {"session_id": "user_1"}}
)
print(f"AI: {response5.content}")
