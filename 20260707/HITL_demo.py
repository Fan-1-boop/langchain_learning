from langgraph.types import interrupt,Command
from langgraph.checkpoint.memory import InMemorySaver
from langchain.tools import tool
from langchain.messages import HumanMessage
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
import os

@tool
def send_email(to:str,subject:str,body:str)->str:
    """发送邮件，需要人工审批"""
    approval=interrupt({
        "action":"send_email",
        "to":to,
        "subject":subject,
        "body":body,
        "message":"请审批是否发送邮件"
    })
    
    if approval.get("approved"):
        # 这里可以调用实际的发送邮件逻辑
        return f"邮件已发送给 {to}，主题：{subject}"
    else:
        return f"邮件发送被拒绝给{approval.get('reason','用户取消')}"
    
checkpointer=InMemorySaver()

agent=create_agent(
    model=init_chat_model(
        model="deepseek-chat",
        api_key=os.getenv("deepseek_api_key"),
        base_url="https://api.deepseek.com",
        model_provider="openai",
        temperature=0
    ),
    tools=[send_email],
    system_prompt="你是一个友好的助手。",
    checkpointer=checkpointer,
    # 在工具调用前暂停
    interrupt_before=['tools'],
)

config={"configurable":{"thread_id":"admin"}}

result=agent.invoke(
    {"messages":[HumanMessage(content="帮我发一封邮件给小明，主题是：问候，内容是：你好，小明！")],},
    config=config
)

print("发起请求")
state=agent.get_state(config)
print(f"状态：{state.next}")
print(f"中断信息：{state.tasks[0].interrupts}")

print("人工审批")
resume_value={"approved":False,"reason":"管理员张三未审批"}
result=agent.invoke(Command(resume=resume_value),config=config)

print(f"最终回复：{result['messages'][-1].content}")
