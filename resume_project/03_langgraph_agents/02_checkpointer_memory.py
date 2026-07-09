"""
LangGraph Checkpointer - 使用检查点保存对话状态
演示 InMemorySaver、SqliteSaver、RedisSaver 的使用
"""

from langgraph.checkpoint.memory import InMemorySaver
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage
import os


class AgentWithMemory:
    """带记忆的 AI Agent"""

    def __init__(self, checkpointer_type: str = "memory"):
        """
        初始化 Agent

        Args:
            checkpointer_type: "memory" (内存), "sqlite" (SQLite文件), "redis" (Redis)
        """
        self.checkpointer_type = checkpointer_type
        self.checkpointer = self._create_checkpointer()
        self.agent = self._create_agent()

    def _create_checkpointer(self):
        """创建检查点保存器"""
        if self.checkpointer_type == "memory":
            print("使用 InMemorySaver（内存存储，重启丢失）")
            return InMemorySaver()

        elif self.checkpointer_type == "sqlite":
            print("使用 SqliteSaver（SQLite 文件持久化）")
            from langgraph.checkpoint.sqlite import SqliteSaver
            return SqliteSaver.from_conn_string("checkpoints.db")

        elif self.checkpointer_type == "redis":
            print("使用 RedisSaver（Redis 高性能存储）")
            from langgraph.checkpoint.redis import RedisSaver
            import redis
            r = redis.Redis(decode_responses=False)
            return RedisSaver(r)

        else:
            raise ValueError(f"不支持的 checkpointer 类型：{self.checkpointer_type}")

    def _create_agent(self):
        """创建 Agent"""
        model = init_chat_model(
            model="deepseek-chat",
            api_key=os.getenv("deepseek_api_key"),
            base_url="https://api.deepseek.com",
            model_provider="openai",
            temperature=0
        )

        agent = create_agent(
            model=model,
            system_prompt="你是一个友好的助手。",
            checkpointer=self.checkpointer,
        )

        return agent

    def chat(self, user_input: str, thread_id: str = "demo_thread"):
        """
        发送消息并获取回复

        Args:
            user_input: 用户输入
            thread_id: 线程ID，用于区分不同的对话
        """
        config = {"configurable": {"thread_id": thread_id}}

        result = self.agent.invoke(
            {"messages": [HumanMessage(content=user_input)]},
            config=config
        )

        return result['messages'][-1].content

    def get_state(self, thread_id: str = "demo_thread"):
        """获取对话状态"""
        config = {"configurable": {"thread_id": thread_id}}
        state = self.agent.get_state(config)
        return {
            "messages": state.values.get('messages', []),
            "next": state.next,
            "message_count": len(state.values.get('messages', []))
        }


def demo_memory_saver():
    """演示 InMemorySaver"""
    print("\n" + "=" * 60)
    print("演示：InMemorySaver（内存存储）")
    print("=" * 60)

    agent = AgentWithMemory(checkpointer_type="memory")

    questions = [
        "我叫小明",
        "我在学 Python",
        "帮我总结一下关于我的信息",
    ]

    for i, q in enumerate(questions, 1):
        response = agent.chat(q, thread_id="demo_1")
        state = agent.get_state("demo_1")

        print(f"\n第 {i} 轮：")
        print(f"消息数：{state['message_count']}")
        print(f"下一步：{state['next']}")
        print(f"回复：{response[:80]}...")


def demo_sqlite_saver():
    """演示 SqliteSaver（持久化）"""
    print("\n" + "=" * 60)
    print("演示：SqliteSaver（SQLite 持久化）")
    print("=" * 60)
    print("注：需要安装 langgraph-checkpoint-sqlite")


def main():
    print("Checkpointer 类型对比：")
    print("-" * 40)
    print("InMemorySaver: 内存存储，重启丢失，适合测试")
    print("SqliteSaver:   SQLite 文件，持久化，推荐日常使用")
    print("PostgresSaver: PostgreSQL 数据库，生产环境")
    print("RedisSaver:    Redis，高性能，支持 TTL 过期")
    print("FileSaver:     JSON 文件存储")

    demo_memory_saver()


if __name__ == "__main__":
    main()
