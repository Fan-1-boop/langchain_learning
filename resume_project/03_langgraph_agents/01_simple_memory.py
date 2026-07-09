"""
LangGraph 记忆系统 - 使用 RunnableWithMessageHistory
演示如何为链添加聊天历史记忆功能
"""

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.chat_history import (
    BaseChatMessageHistory,
    InMemoryChatMessageHistory
)
from langchain_openai import ChatOpenAI
import os


class SimpleChatWithMemory:
    """带记忆的聊天机器人"""

    def __init__(self):
        self.store = {}
        self.chain_with_history = None
        self._build_chain()

    def _get_session_history(self, session_id: str) -> BaseChatMessageHistory:
        """获取或创建会话历史"""
        if session_id not in self.store:
            self.store[session_id] = InMemoryChatMessageHistory()
        return self.store[session_id]

    def _build_chain(self):
        """构建带记忆的链"""
        llm = ChatOpenAI(
            base_url="https://api.deepseek.com",
            api_key=os.getenv("deepseek_api_key"),
            model="deepseek-chat",
            temperature=0.7
        )

        prompt = ChatPromptTemplate.from_messages([
            ("system", "你是一个友好的助手。"),
            MessagesPlaceholder(variable_name="history"),
            ("human", "{input}")
        ])

        chain = prompt | llm

        self.chain_with_history = RunnableWithMessageHistory(
            chain,
            get_session_history=self._get_session_history,
            input_messages_key="input",
            history_messages_key="history",
        )

    def chat(self, user_input: str, session_id: str = "default"):
        """发送消息并获取回复"""
        response = self.chain_with_history.invoke(
            {"input": user_input},
            config={"configurable": {"session_id": session_id}}
        )
        return response.content

    def get_history(self, session_id: str = "default"):
        """获取会话历史"""
        if session_id in self.store:
            return self.store[session_id].messages
        return []


def main():
    print("=" * 60)
    print("带记忆的聊天机器人演示")
    print("=" * 60)

    chatbot = SimpleChatWithMemory()

    # 测试对话 1
    print("\n--- 用户 1 的对话 ---")
    response = chatbot.chat("我叫张三", session_id="user_1")
    print(f"AI: {response}")

    response = chatbot.chat("我叫什么？", session_id="user_1")
    print(f"AI: {response}")

    # 测试对话 2（独立记忆）
    print("\n--- 用户 2 的对话 ---")
    response = chatbot.chat("我叫李四", session_id="user_2")
    print(f"AI: {response}")

    response = chatbot.chat("我叫什么？", session_id="user_2")
    print(f"AI: {response}")

    # 验证用户 1 的记忆还在
    print("\n--- 验证用户 1 的记忆 ---")
    response = chatbot.chat("再说一次我叫什么？", session_id="user_1")
    print(f"AI: {response}")

    # 查看历史
    print("\n--- 用户 1 的完整历史 ---")
    history = chatbot.get_history("user_1")
    for msg in history:
        print(f"{msg.type}: {msg.content}")


if __name__ == "__main__":
    main()
