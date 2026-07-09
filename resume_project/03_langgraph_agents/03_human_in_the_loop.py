"""
Human-in-the-Loop (HITL) 人机交互
演示如何在 Agent 执行流程中插入人工审批环节
"""

from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import InMemorySaver
from langchain.tools import tool
from langchain.messages import HumanMessage
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
import os


@tool
def send_email(to: str, subject: str, body: str) -> str:
    """发送邮件，需要人工审批"""
    # 使用 interrupt 暂停执行，等待人工审批
    approval = interrupt({
        "action": "send_email",
        "to": to,
        "subject": subject,
        "body": body,
        "message": "请审批是否发送邮件"
    })

    if approval.get("approved"):
        # 这里可以调用实际的发送邮件逻辑
        return f"✅ 邮件已发送给 {to}，主题：{subject}"
    else:
        reason = approval.get("reason", "用户取消")
        return f"❌ 邮件发送被拒绝：{reason}"


class HumanInTheLoopAgent:
    """支持人机交互的 Agent"""

    def __init__(self, interrupt_before: list = None):
        self.checkpointer = InMemorySaver()
        self.interrupt_before = interrupt_before or ['tools']

        self.agent = self._create_agent()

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
            tools=[send_email],
            system_prompt="你是一个友好的助手。",
            checkpointer=self.checkpointer,
            interrupt_before=self.interrupt_before,
        )

        return agent

    def send_request(self, user_input: str, thread_id: str = "admin"):
        """发送请求，可能会触发中断"""
        config = {"configurable": {"thread_id": thread_id}}

        result = self.agent.invoke(
            {"messages": [HumanMessage(content=user_input)]},
            config=config
        )

        state = self.agent.get_state(config)

        return {
            "result": result,
            "state": state,
            "next": state.next,
            "interrupts": state.tasks[0].interrupts if state.tasks else None
        }

    def resume(self, resume_value: dict, thread_id: str = "admin"):
        """恢复执行"""
        config = {"configurable": {"thread_id": thread_id}}
        result = self.agent.invoke(Command(resume=resume_value), config=config)
        return result


def demo_email_approval():
    """演示邮件审批流程"""
    print("=" * 60)
    print("HITL 演示：邮件审批")
    print("=" * 60)

    agent = HumanInTheLoopAgent(interrupt_before=['tools'])

    # 1. 用户发起请求
    print("\n1. 用户发起请求")
    print("-" * 40)
    result = agent.send_request(
        "帮我发一封邮件给小明，主题是：问候，内容是：你好，小明！"
    )

    print(f"状态：{result['next']}")

    if result['interrupts']:
        print(f"中断信息：{result['interrupts']}")

    # 2. 人工审批（拒绝）
    print("\n2. 人工审批（拒绝）")
    print("-" * 40)
    resume_value = {"approved": False, "reason": "管理员张三未审批"}
    final_result = agent.resume(resume_value)
    print(f"最终回复：{final_result['messages'][-1].content}")

    # 3. 再次尝试（这次批准）
    print("\n3. 再次发起请求并批准")
    print("-" * 40)
    result = agent.send_request(
        "再发一封邮件给小红，主题是：通知，内容是：会议改到下午3点。",
        thread_id="admin_2"
    )

    print(f"状态：{result['next']}")

    resume_value = {"approved": True}
    final_result = agent.resume(resume_value, thread_id="admin_2")
    print(f"最终回复：{final_result['messages'][-1].content}")


def two_interrupt_methods():
    """演示两种中断方式"""
    print("\n" + "=" * 60)
    print("两种中断方式对比")
    print("=" * 60)

    print("方式 1: interrupt_before=['tools']")
    print("  - 在 Agent 创建时配置")
    print("  - 作用范围：所有工具调用前都会中断")
    print("  - 适合：需要对所有工具调用进行审批")

    print("\n方式 2: interrupt() 在工具内部")
    print("  - 在工具函数内部调用")
    print("  - 作用范围：只在特定工具执行时中断")
    print("  - 适合：只对敏感操作进行审批")


def main():
    demo_email_approval()
    two_interrupt_methods()


if __name__ == "__main__":
    main()
